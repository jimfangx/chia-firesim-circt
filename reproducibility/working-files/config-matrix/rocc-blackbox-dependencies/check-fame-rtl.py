from pathlib import Path
import hashlib, json, os, re, subprocess
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
out = work / 'fame-probe'
contract = json.loads((work / 'contract.json').read_text())['modules'][0]
static = json.loads((work / 'static-verification.json').read_text())
source = work / 'RoccBlackBox.v'
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(source) == contract['source_sha256']
inputs = [p for p in contract['ports'] if p['direction'] == 'input' and p['name'] != 'clock']
outputs = [p for p in contract['ports'] if p['direction'] == 'output']
defined = [p for p in outputs if p['name'] in static['defined_outputs']]
lines = ['module tb;',
 'integer cycle=0,hostCycles=0,checks=0,disabledCycles=0,earlyOutputs=0,invalidPayloads=0,resetCycles=0,actualEdges=0,expectedEdges=0;',
 "integer unsigned seed=32'h17c9ed35;",
 'function automatic integer unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction',
 'logic ref_clk=0,hostClock=0,hostReset=1,tickValid=0,tickBits=0;wire tickReady;',
 'bit expectedEnabled=0,didStep=0,finish,stepEdge;integer hostWait;']
for port in inputs + outputs:
    lines.append(('logic' if port['direction'] == 'input' else 'wire') +
                 f' [{port["width"]-1}:0] {port["name"]}' + ('=0;' if port['direction'] == 'input' else ';'))
for port in inputs:
    name = port['name']
    lines.append(f'logic v_{name}=1;integer delay_{name};wire ready_{name};')
for port in outputs:
    name = port['name']
    lines.append(f'logic ready_{name}=0;wire valid_{name};wire [{port["width"]-1}:0] native_{name};')
parameters = ','.join('.' + p['name'] + '(' + p['value'] + ')' for p in contract['parameters'])
connections = ','.join('.' + p['name'] + '(' + ('ref_clk' if p['name'] == 'clock' else p['name']) + ')' for p in contract['ports'])
lines.append('RoccBlackBox #(' + parameters + ') reference(' + connections + ');')
connections = ['.hostClock(hostClock)', '.hostReset(hostReset)', '.tick_sink_ready(tickReady)',
               '.tick_sink_valid(tickValid)', '.tick_sink_bits(tickBits)']
for port in inputs:
    name = port['name']
    payload = name if name == 'reset' else f'(v_{name}?{name}:~{name})'
    connections += [f'.{name}_sink_ready(ready_{name})', f'.{name}_sink_valid(v_{name})', f'.{name}_sink_bits({payload})']
for port in outputs:
    name = port['name']
    connections += [f'.{name}_source_ready(ready_{name})', f'.{name}_source_valid(valid_{name})', f'.{name}_source_bits(native_{name})']
lines += ['Core dut(' + ','.join(connections) + ');', 'always @(posedge dut.cpu.clock)actualEdges++;',
          'initial begin', 'for(integer n=0;n<6;n++)begin #2;hostClock=1;#2;hostClock=0;end hostReset=0;',
          'for(cycle=0;cycle<6000;cycle++)begin']
for port in inputs:
    if port['name'] != 'reset': lines.append(port['name'] + '={rnd(),rnd(),rnd()};')
lines += ['reset=cycle<12 || (cycle>=2000&&cycle<2012) || (cycle>=4000&&cycle<4012);if(reset)resetCycles++;',
          'didStep=0;for(integer frame=0;frame<20&&!didStep;frame++)begin',
          'tickBits=rnd()%5!=0;hostWait=rnd()%7;']
for port in inputs:
    lines.append('delay_' + port['name'] + '=' + ('0;' if port['name'] == 'reset' else 'rnd()%9;'))
lines += ['for(integer stall=0;stall<128;stall++)begin', 'tickValid=stall>=hostWait;']
for port in inputs:
    name = port['name']
    lines.append(f'v_{name}=stall>=delay_{name};' + ('' if name == 'reset' else f'if(!v_{name})invalidPayloads++;'))
for port in outputs:
    lines.append('ready_' + port['name'] + '=rnd()%4!=0;')
lines += ['#2;finish=tickValid&&tickReady;stepEdge=finish&&expectedEnabled;']
for port in defined:
    name = port['name']
    lines.append(f'if(valid_{name}&&ready_{name})begin if(native_{name}!=={name})$fatal(1,"FAME output differs cycle=%0d host=%0d {name}",cycle,hostCycles);checks++;if(!finish)earlyOutputs++;end')
lines += ['if(stepEdge)expectedEdges++;hostClock=1;ref_clk=stepEdge;#2;hostClock=0;ref_clk=0;#2;hostCycles++;',
          'if(actualEdges!=expectedEdges)$fatal(1,"physical target clock differs host=%0d actual=%0d expected=%0d",hostCycles,actualEdges,expectedEdges);',
          'if(finish)begin expectedEnabled=tickBits;if(stepEdge)didStep=1;else disabledCycles++;']
for port in defined:
    name = port['name']
    lines.append(f'if(native_{name}!=={name})$fatal(1,"post-cycle RoCC state differs cycle=%0d {name}",cycle);checks++;')
lines += ['break;end if(stall==127)$fatal(1,"FAME completion timeout");end end',
          'if(!didStep)$fatal(1,"clock tokens did not enable target");end',
          'if(checks<100000 || disabledCycles<100 || earlyOutputs<100 || invalidPayloads<10000 || resetCycles!=36 || actualEdges!=6000)$fatal(1,"insufficient FAME coverage");',
          r'$display("{\"target_cycles\":%0d,\"host_cycles\":%0d,\"disabled_cycles\":%0d,\"checks\":%0d,\"early_outputs\":%0d,\"invalid_payloads\":%0d,\"reset_cycles\":%0d,\"actual_target_edges\":%0d}",cycle,hostCycles,disabledCycles,checks,earlyOutputs,invalidPayloads,resetCycles,actualEdges);',
          '$finish;end endmodule',
          'module AbstractClockGate(input I,CE,output O);reg enabled;reg bad;initial bad=$test$plusargs("bad-gate");always_latch if(!I)enabled=CE;assign O=I&(enabled|bad);endmodule']
tb = out / 'compare.sv'
tb.write_text('\n'.join(lines) + '\n')
env = dict(os.environ)
env['PATH'] = str(root / '.conda-env/bin') + ':' + env.get('PATH', '')
commands = [[str(root / '.conda-env/bin/verilator'), '--binary', '--timing', '--assert',
             '-Wno-fatal', '-j', '2', '--top-module', 'tb', '--Mdir', str(out / 'obj'),
             str(source), str(out / 'native.sv'), str(tb)],
            [str(out / 'obj/Vtb')], [str(out / 'obj/Vtb'), '+bad-gate']]
record = {'commands': commands, 'started_utc': datetime.now(timezone.utc).isoformat(),
          'source_sha256': digest(source), 'native_rtl_sha256': digest(out / 'native.sv'),
          'testbench_sha256': digest(tb), 'defined_outputs_compared': 11,
          'original_undriven_outputs_not_compared': 40,
          'scope': 'Actual native FAME boundary versus unchanged original RoCC RTL: independent input stalls, invalid payload changes, output backpressure, disabled/held clock tokens, repeated target resets, and actual external clock-edge counts. Bad-gate mutation must fail.'}
for command, name in zip(commands, ['build', 'run', 'bad-gate']):
    with (out / (name + '.log')).open('w') as log:
        run = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    record[name + '_returncode'] = run.returncode
    if (name != 'bad-gate' and run.returncode) or (name == 'bad-gate' and run.returncode == 0): break
record['status'] = 'passed' if record.get('run_returncode') == 0 and record.get('bad-gate_returncode', 0) != 0 else 'failed'
if record['status'] == 'passed':
    record['coverage'] = json.loads(re.search(r'^\{.*\}$', (out / 'run.log').read_text(), re.M)[0])
record['source_unchanged'] = digest(source) == contract['source_sha256']
assert record['source_unchanged']
(out / 'rtl-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print('RoCC native FAME RTL verification', record['status'], record.get('coverage'), flush=True)
raise SystemExit(0 if record['status'] == 'passed' else 1)

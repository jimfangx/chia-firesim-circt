from pathlib import Path
import hashlib, json, os, re, subprocess
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
work = out / 'source-rtl-v2'
work.mkdir(exist_ok=False)
contract = json.loads((out / 'contract.json').read_text())['modules'][0]
static = json.loads((out / 'static-verification.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
source = out / 'RoccBlackBox.v'
assert digest(source) == contract['source_sha256']
ports = contract['ports']
inputs = [p for p in ports if p['direction'] == 'input' and p['name'] != 'clock']
defined = [p for p in ports if p['name'] in static['defined_outputs']]
offset, slices = 0, {}
for port in inputs:
    slices[port['name']] = (offset, port['width'])
    offset += port['width']
lines = ['module tb;', 'logic clock=0;', f'logic [{offset-1}:0] stimulus=0;',
         'logic [63:0] expectedAcc=0; logic expectedValid=0;logic [4:0] expectedRd=0;',
         'integer cycles=0,ticks=0,commands=0,resets=0,checks=0;integer unsigned seed=32\'h29dc7401;',
         'function automatic integer unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction']
connections = []
for port in ports:
    name, width = port['name'], port['width']
    if name == 'clock':
        connections.append('.clock(clock)')
    elif port['direction'] == 'input':
        lo, width = slices[name]
        lines.append(f'wire [{width-1}:0] {name}=stimulus[{lo}+:{width}];')
        connections.append(f'.{name}({name})')
    else:
        lines.append(f'wire [{width-1}:0] {name};')
        connections.append(f'.{name}({name})')
for port in defined:
    lines.append(f'logic [{port["width"]-1}:0] saved_{port["name"]};')
parameters = ','.join('.' + p['name'] + '(' + p['value'] + ')' for p in contract['parameters'])
lines.append('RoccBlackBox #(' + parameters + ') dut(' + ','.join(connections) + ');')
lines += ['initial begin',
          'for(cycles=0;cycles<4096;cycles++)begin',
          f'for(int chunk=0;chunk<{offset};chunk+=32)begin',
          f'for(int bitIndex=0;bitIndex<32 && chunk+bitIndex<{offset};bitIndex++)stimulus[chunk+bitIndex]=(rnd()>>bitIndex)&1;',
          'end', '#1;']
for port in defined:
    lines.append(f'saved_{port["name"]}={port["name"]};')
lines += [f'for(int bitIndex=0;bitIndex<{offset};bitIndex++)begin',
          'stimulus[bitIndex]=~stimulus[bitIndex];#1;']
for port in defined:
    name = port['name']
    lines.append(f'if({name}!==saved_{name})$fatal(1,"combinational path cycle=%0d bit=%0d output={name}",cycles,bitIndex);checks++;')
lines += ['stimulus[bitIndex]=~stimulus[bitIndex];#1;end',
          'if(cycles==0 || rnd()%4!=0)begin',
          'if(reset)begin expectedAcc=0;expectedValid=0;expectedRd=0;resets++;end',
          'else if(rocc_cmd_valid)begin expectedAcc=expectedAcc+rocc_cmd_bits_rs1+rocc_cmd_bits_rs2;expectedValid=rocc_cmd_bits_inst_xd;expectedRd=rocc_cmd_bits_inst_rd;commands++;end',
          'else expectedValid=0;', 'clock=1;#1;clock=0;#1;ticks++;',
          'if(rocc_resp_valid!==expectedValid || rocc_resp_bits_rd!==expectedRd || rocc_resp_bits_data!==expectedAcc)$fatal(1,"source RoCC state mismatch cycle=%0d",cycles);',
          'end', 'end',
          'if(commands<300 || resets<300 || ticks<2000)$fatal(1,"insufficient command/reset/tick coverage");',
          r'$display("{\"cycles\":%0d,\"ticks\":%0d,\"commands\":%0d,\"resets\":%0d,\"no_path_checks\":%0d}",cycles,ticks,commands,resets,checks);',
          '$finish;end endmodule']
# The first edge must reset the original uninitialized source registers.
reset_lo, _ = slices['reset']
lines.insert(lines.index('initial begin') + 1, f'stimulus[{reset_lo}]=1;clock=1;#1;clock=0;#1;stimulus[{reset_lo}]=0;')
tb = work / 'tb.sv'
tb.write_text('\n'.join(lines) + '\n')
env = dict(os.environ)
env['PATH'] = str(root / '.conda-env/bin') + ':' + env.get('PATH', '')
commands = [[str(root / '.conda-env/bin/verilator'), '--binary', '--timing', '--assert',
             '-Wno-fatal', '-j', '2', '--top-module', 'tb', '--Mdir', str(work / 'obj'),
             str(source), str(tb)], [str(work / 'obj/Vtb')]]
record = {'source_sha256': digest(source), 'testbench_sha256': digest(tb),
          'commands': commands, 'input_bits_perturbed': offset, 'defined_outputs_checked': 11,
          'undriven_source_outputs_not_compared': 40, 'started_utc': datetime.now(timezone.utc).isoformat(),
          'scope': 'Original RTL only: bitwise input sensitivity with clock held low, plus randomized command/reset/state checks with skipped target ticks. Native FAME clock/token equivalence is separate.'}
for command, name in zip(commands, ['build', 'run']):
    with (work / (name + '.log')).open('w') as log:
        run = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    record[name + '_returncode'] = run.returncode
    if run.returncode: break
record['status'] = 'passed' if record.get('run_returncode') == 0 else 'failed'
if record['status'] == 'passed':
    record['coverage'] = json.loads(re.search(r'^\{.*\}$', (work / 'run.log').read_text(), re.M)[0])
record['source_unchanged'] = digest(source) == contract['source_sha256']
assert record['source_unchanged']
(work / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print('Original RoCC RTL checks', record['status'], record.get('coverage'), flush=True)
raise SystemExit(0 if record['status'] == 'passed' else 1)

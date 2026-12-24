"""Compare the actual native FAME core boundary with unchanged configured CVA6.

Independent input availability, invalid non-reset payload changes, output
backpressure, held clock tokens and disabled cycles. Reset is always available
and held through each target cycle, as the production ResetPulse bridge does.
The two trace clock indicator bits are excluded from data payloads; actual
physical target clock edges are checked separately. No target state is forced.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
root=Path.cwd();work=Path('/scratch/jfx/fsim-circt/.local/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/cva8');out=work/'fame-probe';contract=json.loads((work/'typed-contract.json').read_text())['modules'][0]
source=root/'.local/config-matrix/baseline-corigine-fased-headers-current/inputs/a828c258ad7a15fcc48f85a7ab022737a6562cd49ddb8477466b0c7362056e94/blackboxes'/contract['source_sha256']/'CVA6CoreBlackbox.preprocessed.sv'
inputs=[p for p in contract['ports'] if p['direction']=='input' and p['name']!='clk_i'];outputs=[p for p in contract['ports'] if p['direction']=='output']
old=(Path('/scratch/jfx/fsim-circt/.local/config-matrix/cva6-blackbox/rtl-sensitivity/tb.sv')).read_text().splitlines()
lines=['module tb;','integer cycle=0,retired=0,reads=0,writes=0,readBeats=0,checks=0,readStalls=0,hostCycles=0,disabledCycles=0,earlyOutputs=0,invalidPayloads=0,resetCycles=0,actualEdges=0,expectedEdges=0;int unsigned seed=32\'h17c9ed35;',
'function automatic int unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction',
'logic ref_clk=0,hostClock=0,hostReset=1,tickValid=0,tickBits=0;wire tickReady;bit expectedEnabled=0,didStep=0,finish,stepEdge;int frame,hostWait;']
for p in inputs+outputs:lines.append(('logic' if p['direction']=='input' else 'wire')+f' [{p["width"]-1}:0] '+p['name']+('=0;' if p['direction']=='input' else ';'))
for p in inputs:
 n=p['name'];lines += [f'logic v_{n}=1;int delay_{n};wire ready_{n};']
for p in outputs:
 n=p['name'];width=366 if n=='trace_o' else p['width'];lines += [f'logic ready_{n}=0;wire valid_{n};wire [{width-1}:0] native_{n};']
parameters=','.join(f'.{p["name"]}(64\'h{int(p["value"]):016x})' for p in contract['parameters'])
lines.append('CVA6CoreBlackbox #('+parameters+') reference('+','.join(f'.{p["name"]}('+('ref_clk' if p['name']=='clk_i' else p['name'])+')' for p in contract['ports'])+');')
connections=['.hostClock(hostClock)','.hostReset(hostReset)','.tick_sink_ready(tickReady)','.tick_sink_valid(tickValid)','.tick_sink_bits(tickBits)']
for p in inputs:
 n=p['name'];payload=n if n=='rst_ni' else f'(v_{n}?{n}:~{n})'
 connections += [f'.{n}_sink_ready(ready_{n})',f'.{n}_sink_valid(v_{n})',f'.{n}_sink_bits({payload})']
for p in outputs:
 n=p['name'];connections += [f'.{n}_source_ready(ready_{n})',f'.{n}_source_valid(valid_{n})',f'.{n}_source_bits(native_{n})']
lines.append('Core dut('+','.join(connections)+');')
lines.append('always @(posedge dut.cpu.clk_i)actualEdges++;')
start=next(i for i,x in enumerate(old) if x.startswith('logic[63:0] memory'))
end=next(i for i,x in enumerate(old) if x.startswith('initial begin'))
lines+=old[start:end]
lines+=old[end:end+3]
lines+=['for(int n=0;n<6;n++)begin #2;hostClock=1;#2;hostClock=0;end hostReset=0;',
'for(cycle=0;cycle<6000;cycle++)begin',
'rst_ni=cycle>=12&&!(cycle>=2000&&cycle<2012)&&!(cycle>=4000&&cycle<4012);if(!rst_ni)begin resetCycles++;rbusy=0;rvalid=0;awSeen=0;wlast=0;bvalid=0;wcount=0;end']
start=next(i for i,x in enumerate(old) if x.startswith('axi_resp_i_ar_ready='))
end=next(i for i,x in enumerate(old) if x.startswith('saved_trace_o='))
lines+=old[start:end]
lines+=['didStep=0;for(frame=0;frame<20&&!didStep;frame++)begin',
 'tickBits=rnd()%5!=0;hostWait=rnd()%7;']
for p in inputs:lines.append(f'delay_{p["name"]}='+('0;' if p['name']=='rst_ni' else 'rnd()%9;'))
lines+=['for(int stall=0;stall<128;stall++)begin', 'tickValid=stall>=hostWait;']
for p in inputs:
 n=p['name'];lines.append(f'v_{n}=stall>=delay_{n};'+('' if n=='rst_ni' else f'if(!v_{n})invalidPayloads++;'))
for p in outputs:lines.append(f'ready_{p["name"]}=rnd()%4!=0;')
lines+=['#2;finish=tickValid&&tickReady;stepEdge=finish&&expectedEnabled;']
for p in outputs:
 n=p['name'];reference="{trace_o[367:185],trace_o[183:1]}" if n=='trace_o' else n
 lines.append(f'if(valid_{n}&&ready_{n})begin if(native_{n}!=={reference})$fatal(1,"FAME output mismatch cycle=%0d host=%0d output={n}",cycle,hostCycles);checks++;if(!finish)earlyOutputs++;end')
lines += ['if(stepEdge)expectedEdges++;hostClock=1;ref_clk=stepEdge;#2;hostClock=0;ref_clk=0;#2;hostCycles++;',
 'if(actualEdges!=expectedEdges)$fatal(1,"target clock schedule differs host=%0d actual=%0d expected=%0d",hostCycles,actualEdges,expectedEdges);',
 'if(finish)begin expectedEnabled=tickBits;if(stepEdge)didStep=1;else disabledCycles++;']
for p in outputs:
 n=p['name'];reference="{trace_o[367:185],trace_o[183:1]}" if n=='trace_o' else n
 lines.append(f'if(native_{n}!=={reference})$fatal(1,"post-cycle physical CPU mismatch cycle=%0d output={n}",cycle);checks++;')
lines+=['break;end if(stall==127)$fatal(1,"FAME completion timeout");end end',
 'if(!didStep)$fatal(1,"clock tokens never enabled CPU");']
start=next(i for i,x in enumerate(old) if x.startswith('if(arTake)'))
end=next(i for i,x in enumerate(old) if x.startswith('if(reads<'))
lines+=old[start:end]
lines+=['if(reads<10||writes<3||retired<100||checks<100000||disabledCycles<100||earlyOutputs<100||invalidPayloads<1000||resetCycles!=36||actualEdges!=6000)$fatal(1,"insufficient FAME/CPU coverage");',
'$display("{\\\"target_cycles\\\":%0d,\\\"host_cycles\\\":%0d,\\\"disabled_cycles\\\":%0d,\\\"retired\\\":%0d,\\\"reads\\\":%0d,\\\"writes\\\":%0d,\\\"checks\\\":%0d,\\\"early_outputs\\\":%0d,\\\"invalid_payloads\\\":%0d,\\\"reset_cycles\\\":%0d}",cycle,hostCycles,disabledCycles,retired,reads,writes,checks,earlyOutputs,invalidPayloads,resetCycles);$finish;end endmodule',
'module AbstractClockGate(input I,CE,output O);reg enabled;reg bad;initial bad=$test$plusargs("bad-gate");always_latch if(!I)enabled=CE;assign O=I&(enabled|bad);endmodule']
tb=out/'compare.sv';tb.write_text('\n'.join(lines)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
commands=[[str(root/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-Wno-BLKANDNBLK','-j','2','--top-module','tb','--Mdir',str(out/'obj'),str(source),str(out/'native.sv'),str(tb)], [str(out/'obj/Vtb')],[str(out/'obj/Vtb'),'+bad-gate']]
record=dict(passed=False,commands=commands,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope=__doc__)
for cmd,label in zip(commands,['build','run','bad-gate']):
 with (out/(label+'.log')).open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
 record[label+'_returncode']=r.returncode
 if (label!='bad-gate' and r.returncode) or (label=='bad-gate' and not r.returncode):break
else:
 record['coverage']=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0]);record['passed']=True
record['sha256']={str(p):sha(p) for p in [Path(__file__),source,tb,out/'native.sv',out/'native.mlir',work/'typed-contract.json',out/'build.log']+list(out.glob('*run.log'))+([out/'bad-gate.log'] if (out/'bad-gate.log').exists() else [])}
record['completed_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();(out/'rtl-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['passed'],record.get('coverage'),flush=True)
raise SystemExit(0 if record['passed'] else 1)

from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=json.loads((root/'.local/config-matrix/hls-external-dependencies-v2-20261122/compiler.json').read_text());assert D(compiler['path'])==compiler['sha256']
cmd=[compiler['path'],str(out/'probe.fir'),'--annotation-file',str(out/'probe.anno.json'),'--output-dir',str(out/'native'),'--rewrite-fame-model-graph-boundary']
with (out/'emit.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0,(out/'emit.log').read_text()
ins=[('ap_rst',1),('ap_start',1),('x',32),('y',32)];outs=[('ap_done',1),('ap_idle',1),('ap_ready',1),('ap_return',32)]
ports=['input hostClock,hostReset,ref_clk,tick_sink_valid,tick_sink_bits','output tick_sink_ready,actualClock']
for n,w in ins:ports += [f'input [{w-1}:0] {n}',f'input {n}_sink_valid',f'output {n}_sink_ready']
for n,w in outs:ports += [f'input {n}_source_ready',f'output {n}_source_valid',f'output [{w-1}:0] {n}_source_bits',f'output [{w-1}:0] ref_{n}']
lines=['module TestTop('+','.join(ports)+');','wire dut_ap_return_source_valid;reg bad_valid;initial bad_valid=$test$plusargs("bad-valid");assign ap_return_source_valid=dut_ap_return_source_valid|bad_valid;']
connections=['.hostClock(hostClock)','.hostReset(hostReset)','.tick_sink_valid(tick_sink_valid)','.tick_sink_ready(tick_sink_ready)','.tick_sink_bits(tick_sink_bits)']
for n,w in ins:
 payload=n if n=='ap_rst' else f'({n}_sink_valid?{n}:~{n})'
 connections += [f'.{n}_sink_valid({n}_sink_valid)',f'.{n}_sink_ready({n}_sink_ready)',f'.{n}_sink_bits({payload})']
for n,w in outs:connections += [f'.{n}_source_ready({n}_source_ready)',f'.{n}_source_valid('+('dut_ap_return_source_valid' if n=='ap_return' else n+'_source_valid')+')',f'.{n}_source_bits({n}_source_bits)']
lines+=['Core dut('+','.join(connections)+');','assign actualClock=dut.cpu.ap_clk;']

lines+=['HLSGCDAccelBlackBox reference(.ap_clk(ref_clk),'+','.join(f'.{n}({n})' for n,w in ins)+','+','.join(f'.{n}(ref_{n})' for n,w in outs)+');','endmodule','module AbstractClockGate(input I,CE,output O);reg enabled;reg bad;integer observed=0;initial bad=$test$plusargs("bad-gate");always @(posedge I)observed<=observed+1;always_latch if(!I)enabled=CE;assign O=I&(enabled|(bad&&observed>32));endmodule']
tb=out/'compare.sv';tb.write_text('\n'.join(lines)+'\n')
native=out/'native';files=[native/'HLSGCDAccelBlackBox.v',native/'HLSGCDAccelBlackBox_flow_control_loop_pipe.v',native/'post-fame-model-graph-boundary.sv',tb]
for p in files[:2]:assert all(x=='0' for x in re.findall(r'#(\d+)',p.read_text()))
pins={str(p):D(p) for p in files+[out/'compare.cpp',out/'probe.fir',out/'probe.anno.json',Path(__file__),out.parent/'proposed-contract.json',out.parent/'source-graph-verification.json']}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
commands=[[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--no-timing','-Wno-fatal','-j','2','--top-module','TestTop','--Mdir',str(out/'obj'),'-CFLAGS','-std=c++17']+list(map(str,files))+[str(out/'compare.cpp')],[str(out/'obj/VTestTop')],[str(out/'obj/VTestTop'),'+bad-gate'],[str(out/'obj/VTestTop'),'+bad-valid']]
record={'compiler':compiler,'emit_command':cmd,'commands':commands,'input_sha256':pins,'scope':'Actual native FAME direct combinational boundary around original HLS top/helper RTL. Physical vendor source and separate identical reference have no output sampling registers. Exact full-source dependency contract follows source-derived current-cycle inputs. Independent channel stalls, invalid payloads, output backpressure, held/disabled clock tokens, repeated synchronous target reset and physical accelerator clock-edge counts; late gate bypass and premature output validity must each fail. Accepted output tokens are compared to the combinational reference before target clock edges; state advances only on expected physical edges. Supporting component test, not whole-software or FPGA execution. C++ drives edges explicitly; only original #0 power-on scheduling delays ignored, with no source edits.'}
for name,cmd in zip(['build','run','bad-gate','bad-valid'],commands):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record[name+'_returncode']=r.returncode
 if (name in ['build','run'] and r.returncode) or (name not in ['build','run'] and not r.returncode):break
record['status']='passed' if record.get('run_returncode')==0 and record.get('bad-gate_returncode',0)!=0 and record.get('bad-valid_returncode',0)!=0 else 'failed'
if record['status']=='passed':record['coverage']=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0])
assert all(D(p)==h for p,h in pins.items())
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],record.get('coverage'),flush=True)
raise SystemExit(0 if record['status']=='passed' else 1)

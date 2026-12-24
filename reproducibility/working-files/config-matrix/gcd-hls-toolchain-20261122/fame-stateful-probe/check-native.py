from pathlib import Path
import hashlib,json,os,re,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=json.loads((root/'.local/config-matrix/blackbox-path-resources-v2-20261122/compiler.json').read_text())
assert D(compiler['path'])==compiler['sha256']
command=[compiler['path'],str(out/'probe.fir'),'--annotation-file',str(out/'probe.anno.json'),'--output-dir',str(out/'native-fixed'),'--rewrite-fame-model-graph-boundary']
with (out/'emit-fixed.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
(out/'emit-fixed.json').write_text(json.dumps({'command':command,'returncode':r.returncode,'compiler':compiler},indent=2)+'\n')
assert r.returncode==0,(out/'emit-fixed.log').read_text()
inputs=[('ap_rst',1),('ap_start',1),('x',32),('y',32)];outputs=[('ap_done',1),('ap_idle',1),('ap_ready',1),('ap_return',32)]
lines=['module tb;', 'integer cycle=0,hostCycles=0,checks=0,disabledCycles=0,earlyOutputs=0,invalidPayloads=0,resetCycles=0,actualEdges=0,expectedEdges=0;',"integer unsigned seed=32'h7313ba5;",'function automatic integer unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction','logic ref_clk=0,hostClock=0,hostReset=1,tickValid=0,tickBits=0;wire tickReady;','bit expectedEnabled=0,didStep=0,finish,stepEdge;integer hostWait;']
for n,w in inputs:lines += [f'logic [{w-1}:0] {n}=0;',f'logic v_{n}=1;integer delay_{n};wire ready_{n};']
for n,w in outputs:lines += [f'wire [{w-1}:0] ref_{n};logic [{w-1}:0] sample_{n}=0;',f'logic ready_{n}=0;wire valid_{n};wire [{w-1}:0] native_{n};']
lines+=['HLSGCDAccelBlackBox reference(.ap_clk(ref_clk),'+','.join(f'.{n}({n})' for n,w in inputs)+','+','.join(f'.{n}(ref_{n})' for n,w in outputs)+');']
lines+=['always @(posedge ref_clk)begin']+[f'sample_{n}<=ref_{n};' for n,w in outputs]+['end']
connections=['.hostClock(hostClock)','.hostReset(hostReset)','.tick_sink_ready(tickReady)','.tick_sink_valid(tickValid)','.tick_sink_bits(tickBits)']
for n,w in inputs:
 payload=n if n=='ap_rst' else f'(v_{n}?{n}:~{n})'
 connections += [f'.{n}_sink_ready(ready_{n})',f'.{n}_sink_valid(v_{n})',f'.{n}_sink_bits({payload})']
for n,w in outputs:connections += [f'.{n}_source_ready(ready_{n})',f'.{n}_source_valid(valid_{n})',f'.{n}_source_bits(native_{n})']
lines += ['Core dut('+','.join(connections)+');','always @(posedge dut.cpu.ap_clk)actualEdges++;','initial begin','for(integer n=0;n<6;n++)begin #2;hostClock=1;#2;hostClock=0;end hostReset=0;','for(cycle=0;cycle<6000;cycle++)begin','x=cycle<1000?84:rnd()%1024;y=cycle<1000?30:rnd()%1024;ap_start=cycle<1000?1:rnd()%5!=0;','ap_rst=cycle<12||(cycle>=2000&&cycle<2012)||(cycle>=4000&&cycle<4012);if(ap_rst)resetCycles++;','didStep=0;for(integer frame=0;frame<20&&!didStep;frame++)begin','tickBits=rnd()%5!=0;hostWait=rnd()%7;']
for n,w in inputs:lines.append('delay_'+n+'='+('0;' if n=='ap_rst' else 'rnd()%9;'))
lines+=['for(integer stall=0;stall<128;stall++)begin','tickValid=stall>=hostWait;']
for n,w in inputs:lines.append(f'v_{n}=stall>=delay_{n};'+('' if n=='ap_rst' else f'if(!v_{n})invalidPayloads++;'))
for n,w in outputs:lines.append(f'ready_{n}=rnd()%4!=0;')
lines+=['#2;finish=tickValid&&tickReady;stepEdge=finish&&expectedEnabled;']
for n,w in outputs:lines.append(f'if(valid_{n}&&ready_{n})begin if(native_{n}!==sample_{n})$fatal(1,"FAME sampled HLS output differs cycle=%0d host=%0d {n}",cycle,hostCycles);checks++;if(!finish)earlyOutputs++;end')
lines+=['if(stepEdge)expectedEdges++;hostClock=1;ref_clk=stepEdge;#2;hostClock=0;ref_clk=0;#2;hostCycles++;','if(actualEdges!=expectedEdges)$fatal(1,"physical HLS clock differs host=%0d actual=%0d expected=%0d",hostCycles,actualEdges,expectedEdges);','if(finish)begin expectedEnabled=tickBits;if(stepEdge)didStep=1;else disabledCycles++;']
for n,w in outputs:lines.append(f'if(native_{n}!==sample_{n})$fatal(1,"post-cycle HLS sample differs {n}");checks++;')
lines+=['break;end if(stall==127)$fatal(1,"FAME completion timeout");end end','if(!didStep)$fatal(1,"clock tokens did not enable target");end','if(checks<50000||disabledCycles<100||earlyOutputs<100||invalidPayloads<10000||resetCycles!=36||actualEdges!=6000)$fatal(1,"insufficient FAME coverage");',r'$display("{\"target_cycles\":%0d,\"host_cycles\":%0d,\"disabled_cycles\":%0d,\"checks\":%0d,\"early_outputs\":%0d,\"invalid_payloads\":%0d,\"reset_cycles\":%0d,\"actual_target_edges\":%0d}",cycle,hostCycles,disabledCycles,checks,earlyOutputs,invalidPayloads,resetCycles,actualEdges);','$finish;end endmodule','module AbstractClockGate(input I,CE,output O);reg enabled;reg bad;initial bad=$test$plusargs("bad-gate");always_latch if(!I)enabled=CE;assign O=I&(enabled|bad);endmodule']
tb=out/'compare.sv';tb.write_text('\n'.join(lines)+'\n')
native=out/'native-fixed';sourcefiles=[native/'HLSGCDAccelBlackBox.v',native/'HLSGCDAccelBlackBox_flow_control_loop_pipe.v'];rtl=native/'post-fame-model-graph-boundary.sv'
originals=json.loads((out.parent/'mirror.json').read_text())['generated_sha256']
for p in sourcefiles:
 original=next(Path(f) for f in originals if Path(f).name==p.name)
 assert p.read_bytes() in [original.read_bytes(),original.read_bytes()[:-1]] and original.read_bytes().endswith(b'\n')
pins={str(p):D(p) for p in sourcefiles+[rtl,tb,out/'probe.fir',out/'probe.anno.json',Path(__file__)]}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
commands=[[str(root/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-Wno-ZERODLY','-j','2','--top-module','tb','--Mdir',str(out/'obj')]+list(map(str,sourcefiles+[rtl,tb])),[str(out/'obj/Vtb')],[str(out/'obj/Vtb'),'+bad-gate']]
record={'compiler':compiler,'commands':commands,'input_sha256':pins,'scope':'Actual native FAME registered boundary around unchanged HLS external RTL versus same original HLS with source-equivalent four sampling registers. Independent channel stalls, invalid payloads, output backpressure, held/disabled clock tokens, repeated synchronous target reset and actual physical accelerator clock-edge counts. Gate-bypass mutation must fail. Fixture samples are test-only, not a modification of the whole original target or a direct combinational HLS dependency contract. Original source #0 initialization treated as immediate by Verilator.'}
for name,cmd in zip(['build','run','bad-gate'],commands):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record[name+'_returncode']=r.returncode
 if (name!='bad-gate' and r.returncode) or (name=='bad-gate' and not r.returncode):break
record['status']='passed' if record.get('run_returncode')==0 and record.get('bad-gate_returncode',0)!=0 else 'failed'
if record['status']=='passed':record['coverage']=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0])
assert all(D(p)==h for p,h in pins.items())
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],record.get('coverage'),flush=True)
raise SystemExit(0 if record['status']=='passed' else 1)

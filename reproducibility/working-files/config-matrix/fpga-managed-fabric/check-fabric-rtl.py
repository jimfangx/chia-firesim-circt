"""Original full fabric versus native at every public pin, with held tokens.

Independent per-channel tokens exercise buffers, arbitration and ID/echo routing;
these component traces do not claim causal AXI transactions. Separate complete
stream-engine tests provide the causal MMIO/AXI workload.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-fabric';env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,out,stage,negative=False):
 cmd=list(map(str,cmd))
 with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
 if negative:assert p.returncode!=0 and 'RTL compare' in (out/(stage+'.log')).read_text()
 else:assert p.returncode==0,(stage,p.returncode,str(out/(stage+'.log')))
 return cmd
def ports(text,module):
 header=re.sub(r'//[^\n]*','',text.split('module '+module+'(',1)[1].split(');',1)[0]);out=[];direction=None;width=''
 for entry in header.split(','):
  entry=entry.strip();m=re.fullmatch(r'(input|output)\s*(\[[^\]]+\])?\s*(\w+)',entry)
  if m:direction,width,name=m.groups();width=width or ''
  else:assert direction and re.fullmatch(r'\w+',entry),entry;name=entry
  out.append((direction,width,name))
 return out
for label,count,address,ids in [('single',1,64,4),('triple',3,64,4),('triple-echo',3,22,1),('zero-id',3,22,0),('seventeen',17,64,4)]:
 out=w/'rtl'/label;out.mkdir(parents=True,exist_ok=True);commands=[];commands.append(run([r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-fabric-test',out,count,address,ids],out,'generate'));commands.append(run([r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test',out/'native.mlir',out/'native.sv'],out,'emit'))
 source=w/'reference'/label/'FPGAManagedFabricReference.v';sourcePorts=ports(source.read_text(),'FPGAManagedFabricReference');nativePorts=ports((out/'native.sv').read_text(),'NativeFabric');nativeMap={re.sub(r'^source_(\d+)_',r'sources_\1_',n):(d,width,n) for d,width,n in nativePorts}
 assert {(n,d,width) for d,width,n in sourcePorts}=={(norm,d,width) for norm,(d,width,_) in nativeMap.items()},(label,set(n for _,_,n in sourcePorts)^set(nativeMap))
 inputs={n:(d,width) for d,width,n in sourcePorts if d=='input'};outputs={n:(d,width) for d,width,n in sourcePorts if d=='output'};groups={}
 for name in inputs:
  m=re.fullmatch(r'(.+)_(valid|ready|bits_.+)',name)
  if m:groups.setdefault(m[1],[]).append(name)
 lines=['module tb;integer cycles=0,checks=0,inputTransfers=0,outputTransfers=0,resetPulses=0;logic[31:0] rng=32\'h62e98a15;logic clock=0,reset=1;integer chosen;']
 for direction,width,name in sourcePorts:
  if name in ['clock','reset']:continue
  lines.append(('logic '+width+' '+name+"='0;") if direction=='input' else ('wire '+width+' g_'+name+';'))
 for _,width,name in nativePorts:
  if nativeMap.get(re.sub(r'^source_(\d+)_',r'sources_\1_',name),(None,))[0]=='output':lines.append('wire '+width+' n_'+name+';')
 sourceCon=[];nativeCon=[]
 for direction,width,name in sourcePorts:
  sourceCon.append('.'+name+'('+ (name if direction=='input' else 'g_'+name)+')');nn=nativeMap[name][2];expr=name if direction=='input' else 'n_'+nn
  if direction=='input' and 'bits_echo_extra_id' in name:expr='('+name+" ^ ((cycles>50&&$test$plusargs(\"corrupt-echo\"))?'d1:'d0))"
  nativeCon.append('.'+nn+'('+expr+')')
 lines+=['FPGAManagedFabricReference golden('+','.join(sourceCon)+');','NativeFabric native('+','.join(nativeCon)+');']
 validGroups=[]
 for group,names in groups.items():
  if group+'_valid' in inputs:validGroups.append(group);lines.append('bit hold_'+group+'=0;')
 lines.append("task randomizeInputs;begin rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};")
 for group,names in groups.items():
  if group+'_ready' in inputs:lines.append(f'{group}_ready=rng[{(len(group)*7)%31}];')
 for gi,group in enumerate(validGroups):
  lines.append('if(reset)begin '+group+'_valid=0;hold_'+group+'=0;end else if(!hold_'+group+')begin')
  lines.append(f'{group}_valid=rng[{gi%31}];chosen=(rng>>{gi%8})%{count};')
  for name in groups[group]:
   if '_bits_' not in name:continue
   suffix=name.split('_bits_',1)[1]
   if suffix=='id':expr='0' if group.startswith('sources_') else (f'(chosen&{(1<<ids)-1})' if ids else '0')
   elif suffix=='echo_extra_id':expr=f'chosen>>{ids}'
   elif suffix=='data':expr="{16{rng}}"
   elif suffix=='addr':expr="{rng,rng^32'h71e94b62}"
   elif suffix=='len':expr='rng[3:0]'
   elif suffix=='size':expr='6'
   elif suffix=='burst':expr='1'
   elif suffix=='strb':expr="{2{rng}}"
   elif suffix=='last':expr='rng[5]'
   else:expr='rng'
   lines.append(name+'='+expr+';')
  lines.append('end')
 lines.append('end endtask\ntask tick;begin randomizeInputs();#1;')
 for name in outputs:
  nn=nativeMap[name][2];gate=(name.split('_bits_',1)[0]+'_valid') if '_bits_' in name else None
  if gate:
   assert gate in outputs;condition='g_'+gate
  else:condition='1'
  lines.append(f'if(({condition})&&g_{name}!==n_{nn})$fatal(1,"RTL compare {name} cycle=%0d g=%h n=%h",cycles,g_{name},n_{nn});checks++;')
 for group in validGroups:
  assert group+'_ready' in outputs
  lines.append(f'hold_{group}={group}_valid&&!g_{group}_ready;if(!reset&&{group}_valid&&g_{group}_ready)inputTransfers++;')
 for group in groups:
  if group+'_ready' in inputs and group+'_valid' in outputs:lines.append(f'if(!reset&&g_{group}_valid&&{group}_ready)outputTransfers++;')
 lines.append('clock=1;#1;clock=0;#1;cycles++;end endtask\ninitial begin for(int i=0;i<8;i++)tick();reset=0;for(int i=0;i<5000;i++)tick();reset=1;resetPulses++;for(int i=0;i<3;i++)tick();reset=0;for(int i=0;i<5000;i++)tick();')
 lines.append('if(inputTransfers<100||outputTransfers<100)$fatal(1,"insufficient fabric traffic");$display("{\\"cycles\\":%0d,\\"checks\\":%0d,\\"input_transfers\\":%0d,\\"output_transfers\\":%0d,\\"reset_pulses\\":%0d}",cycles,checks,inputTransfers,outputTransfers,resetPulses);$finish;end endmodule')
 tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n');commands.append(run([r/'.conda-env/bin/verilator','--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',out/'obj',source,out/'native.sv',tb],out,'build'));commands.append(run([out/'obj/Vtb'],out,'run'));coverage=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0]);negative=False
 if label=='triple-echo':commands.append(run([out/'obj/Vtb','+corrupt-echo'],out,'echo-negative',True));negative=True
 row=dict(label=label,passed=True,scope=__doc__,coverage=coverage,echo_negative_detected=negative,commands=commands,evidence_sha256={str(p):sha(p) for p in [source,out/'native.mlir',out/'native.sv',tb,w/'reference-scalac.json',w/'current-source-scalac.json',w/'build-status.json',Path(__file__)]});(out/'verification.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,coverage,'echo negative',negative,flush=True)
(w/'rtl-verification.json').write_text(json.dumps(dict(passed=all(x['passed'] for x in rows),scope=__doc__,rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

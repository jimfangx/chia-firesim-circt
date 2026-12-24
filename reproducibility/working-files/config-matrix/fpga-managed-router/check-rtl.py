"""Causal all-pin original/native NastiRouter comparisons, including repeated IDs."""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-router';env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ports(text,module):
 header=re.sub(r'//[^\n]*','',text.split('module '+module+'(',1)[1].split(');',1)[0]);out=[];direction=None;width=''
 for entry in header.split(','):
  entry=entry.strip();m=re.fullmatch(r'(input|output)\s*(\[[^\]]+\])?\s*(\w+)',entry)
  if m:direction,width,name=m.groups();width=width or ''
  else:assert direction and re.fullmatch(r'\w+',entry),entry;name=entry
  out.append((direction,width,name))
 return out
def run(cmd,out,stage,negative=False):
 cmd=list(map(str,cmd))
 with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
 if negative:assert p.returncode!=0 and 'RTL compare' in (out/(stage+'.log')).read_text()
 else:assert p.returncode==0,(stage,p.returncode,str(out/(stage+'.log')))
 return cmd
for row in json.loads((w/'generation.json').read_text())['cases']:
 label=row['label'];n=row['slaves'];ids=row['id_bits'];base=row['base'];out=w/'cases'/label;source=out/'FPGAManagedControlRouterReference.v';native=out/'native.sv'
 if os.environ.get('ROUTER_CASE') and label!=os.environ['ROUTER_CASE']:continue
 sp=ports(source.read_text(),'FPGAManagedControlRouterReference');np=ports(native.read_text(),'NativeControlRouter')
 sourceMap={name.removeprefix('io_'):(direction,width,name) for direction,width,name in sp};nativeMap={name:(direction,width,name) for direction,width,name in np}
 assert {(name,d,width) for name,(d,width,_) in sourceMap.items()}=={(name,d,width) for name,(d,width,_) in nativeMap.items()},(label,set(sourceMap)^set(nativeMap))
 inputs={name for name,(direction,_,_) in sourceMap.items() if direction=='input'};outputs=set(sourceMap)-inputs
 lines=[f'module tb;localparam N={n},TAGS={1<<ids};integer cycles=0,checks=0,awAccepted=0,arAccepted=0,wAccepted=0,bAccepted=0,rAccepted=0,errorRequests=0,resetPulses=0,maxAW0=0,maxAR0=0;logic[31:0] rng=32\'h719a62df;logic clock=0,reset=1;bit awHeld=0,arHeld=0,wHeld=0;int awFlight[TAGS],arFlight[TAGS];',
 'typedef struct {int target;int id;int remaining;} Request;Request writePlan[$];Request awQ[N][$];Request readQ[N][$];int bQ[N][$];Request item;integer ignored;']
 for name,(direction,width,_) in sourceMap.items():
  if name in ['clock','reset']:continue
  lines.append(('logic '+width+' '+name+"='0;") if direction=='input' else ('wire '+width+' g_'+name+';wire '+width+' n_'+name+';'))
 scon=[];ncon=[]
 for name,(direction,width,physical) in sourceMap.items():
  expr=name if direction=='input' else 'g_'+name;scon.append('.'+physical+'('+expr+')')
  expr=name if direction=='input' else 'n_'+name
  if re.fullmatch(r'slave_\d+_b_bits_id',name):expr='('+name+" ^ ((cycles>300&&$test$plusargs(\"wrong-tag\"))?'d1:'d0))"
  ncon.append('.'+name+'('+expr+')')
 lines+=['FPGAManagedControlRouterReference golden('+','.join(scon)+');','NativeControlRouter native('+','.join(ncon)+');']
 lines+=['function automatic int randomID();if(cycles<200)randomID=0;else randomID='+('((rng&3)|(((rng>>6)%4)<<6))' if ids>6 else f'(rng&{(1<<ids)-1})')+';endfunction',
 'task driveInputs;integer target;begin rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};',
 'if(reset)begin awHeld=0;arHeld=0;wHeld=0;master_aw_valid=0;master_ar_valid=0;master_w_valid=0;master_b_ready=0;master_r_ready=0;writePlan.delete();for(int t=0;t<TAGS;t++)begin awFlight[t]=0;arFlight[t]=0;end']
 for i in range(n):lines.append(f'awQ[{i}].delete();readQ[{i}].delete();bQ[{i}].delete();slave_{i}_b_valid=0;slave_{i}_r_valid=0;slave_{i}_aw_ready=0;slave_{i}_ar_ready=0;slave_{i}_w_ready=0;')
 lines+=['end else begin master_b_ready=(cycles>220)&&rng[12];master_r_ready=(cycles>200)&&rng[17];',
 'if(!awHeld)begin master_aw_valid=(cycles>=16)&&((cycles<200)||rng[3]);',
 f'target=(cycles<200)?(cycles%N):((rng>>5)%(N+1));master_aw_bits_addr=(target==N)?0:64\'d{base}+target*128+(rng&60);master_aw_bits_id=randomID();master_aw_bits_len=(cycles<200)?0:((rng>>13)&3);']
 for channel in ['aw','ar']:
  if channel=='ar':lines+=['end if(!arHeld)begin master_ar_valid=(cycles>=16)&&((cycles<200)||rng[7]);',f'target=(cycles<200)?(cycles%N):((rng>>9)%(N+1));master_ar_bits_addr=(target==N)?0:64\'d{base}+target*128+(rng&60);master_ar_bits_id=randomID();master_ar_bits_len=(cycles<200)?0:((rng>>16)&7);']
  for name in sorted(inputs):
   if not name.startswith('master_'+channel+'_bits_'):continue
   suffix=name.split('_bits_',1)[1]
   if suffix in ['addr','id','len']:continue
   lines.append(name+'='+('2' if suffix=='size' else '1' if suffix=='burst' else 'rng')+';')
 lines+=['end if(!wHeld)begin master_w_valid=(cycles<16)||(!writePlan.empty()&&rng[9]);master_w_bits_last=(cycles<16)||(!writePlan.empty()&&writePlan[0].remaining==0);master_w_bits_data=rng;master_w_bits_id=rng;master_w_bits_strb=rng[3:0];master_w_bits_user=rng[4];end']
 for i in range(n):
  prefix=f'slave_{i}_'
  lines += [f'{prefix}aw_ready=(cycles<200)||rng[{(i*3)%31}];{prefix}ar_ready=(cycles<200)||rng[{(i*3+5)%31}];{prefix}w_ready=rng[{(i*3+10)%31}];',
    f'if(!{prefix}b_valid)begin {prefix}b_valid=(cycles>220)&&!bQ[{i}].empty()&&rng[{(i+8)%31}];if({prefix}b_valid)begin {prefix}b_bits_id=bQ[{i}][0];{prefix}b_bits_resp=rng[1:0];{prefix}b_bits_user=rng[4];end end',
    f'if(!{prefix}r_valid)begin {prefix}r_valid=(cycles>200)&&!readQ[{i}].empty()&&rng[{(i+12)%31}];if({prefix}r_valid)begin {prefix}r_bits_id=readQ[{i}][0].id;{prefix}r_bits_last=(readQ[{i}][0].remaining==0);{prefix}r_bits_data=rng^32\'d{i};{prefix}r_bits_resp=rng[5:4];{prefix}r_bits_user=rng[6];end end']
 lines+=['end end endtask','task tick;integer target;begin driveInputs();#1;',
 'if($test$plusargs("trace"))begin if(cycles>198&&cycles<225)$display("STATE cycle=%0d rq=%0d svalid=%0d sready=%0d rid=%0d rlast=%0d errvalid=%0d responding=%0d left=%0d",cycles,readQ[0].size(),slave_0_r_valid,g_slave_0_r_ready,slave_0_r_bits_id,slave_0_r_bits_last,golden.router.err_slave.r_queue_io_deq_valid,golden.router.err_slave.responding,golden.router.err_slave.beats_left);if(master_ar_valid&&g_master_ar_ready)$display("AR cycle=%0d id=%0d len=%0d addr=%h flight0=%0d flight1=%0d",cycles,master_ar_bits_id,master_ar_bits_len,master_ar_bits_addr,arFlight[0],arFlight[1]);if(g_master_r_valid&&master_r_ready)$display("R cycle=%0d id=%0d last=%0d flight0=%0d flight1=%0d",cycles,g_master_r_bits_id,g_master_r_bits_last,arFlight[0],arFlight[1]);end']
 for name in sorted(outputs):
  gate='g_'+name.split('_bits_',1)[0]+'_valid' if '_bits_' in name else '1'
  lines.append(f'if(({gate})&&g_{name}!==n_{name})$fatal(1,"RTL compare {name} cycle=%0d g=%h n=%h",cycles,g_{name},n_{name});checks++;')
 lines+=['if(!reset)begin',f'if(master_aw_valid&&g_master_aw_ready)begin target=(master_aw_bits_addr<64\'d{base})?N:((master_aw_bits_addr-64\'d{base})/128);if(target>=N)target=N;item.target=target;item.id=master_aw_bits_id;item.remaining=master_aw_bits_len;writePlan.push_back(item);if(target<N)awQ[target].push_back(item);else errorRequests++;awAccepted++;awFlight[item.id]++;if(awFlight[0]>maxAW0)maxAW0=awFlight[0];awHeld=0;end else awHeld=master_aw_valid;',
 f'if(master_ar_valid&&g_master_ar_ready)begin target=(master_ar_bits_addr<64\'d{base})?N:((master_ar_bits_addr-64\'d{base})/128);if(target>=N)target=N;item.target=target;item.id=master_ar_bits_id;item.remaining=master_ar_bits_len;if(target<N)readQ[target].push_back(item);else errorRequests++;arAccepted++;arFlight[item.id]++;if(arFlight[0]>maxAR0)maxAR0=arFlight[0];arHeld=0;end else arHeld=master_ar_valid;',
 'if(master_w_valid&&g_master_w_ready)begin if(writePlan.empty())$fatal(1,"W accepted without AW");if(master_w_bits_last!==(writePlan[0].remaining==0))$fatal(1,"W burst mismatch");if(master_w_bits_last)item=writePlan.pop_front();else writePlan[0].remaining--;wAccepted++;wHeld=0;end else wHeld=master_w_valid;',
 'if(g_master_b_valid&&master_b_ready)begin if(awFlight[g_master_b_bits_id]==0)$fatal(1,"untracked master B");awFlight[g_master_b_bits_id]--;bAccepted++;end',
 'if(g_master_r_valid&&master_r_ready)begin if(arFlight[g_master_r_bits_id]==0)$fatal(1,"untracked master R");if(g_master_r_bits_last)arFlight[g_master_r_bits_id]--;rAccepted++;end']
 for i in range(n):
  prefix=f'slave_{i}_'
  lines += [f'if(g_{prefix}w_valid&&{prefix}w_ready)begin if(awQ[{i}].empty())$fatal(1,"slave W without AW");if(g_{prefix}w_bits_last!==(awQ[{i}][0].remaining==0))$fatal(1,"slave W burst mismatch");if(g_{prefix}w_bits_last)begin item=awQ[{i}].pop_front();bQ[{i}].push_back(item.id);end else awQ[{i}][0].remaining--;end',
 f'if({prefix}b_valid&&g_{prefix}b_ready)begin ignored=bQ[{i}].pop_front();{prefix}b_valid=0;end',
 f'if({prefix}r_valid&&g_{prefix}r_ready)begin if({prefix}r_bits_last)item=readQ[{i}].pop_front();else readQ[{i}][0].remaining--;{prefix}r_valid=0;end']
 # Inputs must remain unchanged through the accepting clock edge. Delay all
 # response-valid clears until after the edge; queue model updates are local.
 for i in range(n):
  for ch in ['b','r']:
   old=f'if(slave_{i}_{ch}_valid&&g_slave_{i}_{ch}_ready)begin'
   # Save acceptance before queue updates, and clear valid after clock below.
   lines.insert(lines.index('if(!reset)begin'),f'bit_clear_{i}_{ch}=(!reset&&slave_{i}_{ch}_valid&&g_slave_{i}_{ch}_ready);')
   lines=[line.replace(f'slave_{i}_{ch}_valid=0;end',f'end') if line.startswith(old) else line for line in lines]
   lines.insert(1,f'bit bit_clear_{i}_{ch}=0;')
 lines+=['end clock=1;#1;clock=0;#1;']
 for i in range(n):
  for ch in ['b','r']:lines.append(f'if(bit_clear_{i}_{ch})slave_{i}_{ch}_valid=0;')
 lines+=['cycles++;end endtask','initial begin for(int i=0;i<8;i++)tick();reset=0;for(int i=0;i<8000;i++)tick();reset=1;resetPulses++;for(int i=0;i<4;i++)tick();reset=0;for(int i=0;i<8000;i++)tick();']
 expected=min(n,64//(1<<ids)) if ids<=6 else 1
 lines += [f'if(maxAW0!={expected}||maxAR0!={expected})$fatal(1,"repeated-ID limit wrong aw=%0d ar=%0d expected={expected}",maxAW0,maxAR0);',
 'if(awAccepted<100||arAccepted<100||wAccepted<100||bAccepted<50||rAccepted<100||errorRequests<5)$fatal(1,"insufficient router traffic");',
 '$display("{\\"cycles\\":%0d,\\"checks\\":%0d,\\"aw\\":%0d,\\"ar\\":%0d,\\"w\\":%0d,\\"b\\":%0d,\\"r\\":%0d,\\"error_requests\\":%0d,\\"max_aw_id0\\":%0d,\\"max_ar_id0\\":%0d}",cycles,checks,awAccepted,arAccepted,wAccepted,bAccepted,rAccepted,errorRequests,maxAW0,maxAR0);$finish;end endmodule']
 text='\n'.join(lines)+'\n'
 # Avoid a Verilator queue temporary that is stale after another expression
 # pops the same queue: use constant array indices for queue methods.
 for queue in ['awQ','readQ']:
  original=f'if(target<N){queue}[target].push_back(item);else errorRequests++;'
  replacement='case(target)'+''.join(f'{i}:{queue}[{i}].push_back(item);' for i in range(n))+'default:errorRequests++;endcase '
  assert original in text;text=text.replace(original,replacement)
 # Make queue mutation explicit: this Verilator version can eliminate a
 # pop_front whose assigned return value is otherwise dead.
 text=re.sub(r'item=([A-Za-z0-9_\[\]]+)\.pop_front\(\);',r'begin item=\1[0];\1.delete(0);end ',text)
 text=re.sub(r'ignored=([A-Za-z0-9_\[\]]+)\.pop_front\(\);',r'\1.delete(0);',text)
 text=re.sub(r'!([A-Za-z0-9_\[\]]+)\.empty\(\)',r'(\1.size()!=0)',text)
 text=re.sub(r'([A-Za-z0-9_\[\]]+)\.empty\(\)',r'(\1.size()==0)',text)
 tb=out/'tb.sv';tb.write_text(text);commands=[]
 commands.append(run([r/'.conda-env/bin/verilator','--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',out/'obj',source,native,tb],out,'build'))
 commands.append(run([out/'obj/Vtb'],out,'run'));coverage=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0]);negative=False
 if label=='triple':commands.append(run([out/'obj/Vtb','+wrong-tag'],out,'wrong-tag-negative',True));negative=True
 proof=dict(label=label,passed=True,coverage=coverage,wrong_tag_negative_detected=negative,commands=commands,evidence_sha256={str(p):sha(p) for p in [source,native,tb,out/'generation.json',Path(__file__)]})
 (out/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');rows.append(proof);print(label,coverage,'negative',negative,flush=True)
(w/'rtl-verification.json').write_text(json.dumps(dict(passed=True,scope=__doc__,cases=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

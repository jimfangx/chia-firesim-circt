"""Complete original/source FPGA engine versus native, including all AXI transport.

The source engine, register file, buffers, crossbar, arbitration and ID indexing
remain intact. A causal physical AXI slave checks addresses, burst boundaries,
source-tagged data and response routing while MMIO fills/drains CPU rings.
This is a selected component integration check, not platform CDC or formal proof.
"""
from pathlib import Path
import datetime, hashlib, json, os, re, subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-fabric';env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,out,stage):
 cmd=list(map(str,cmd))
 with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
 assert p.returncode==0,(stage,p.returncode,str(out/(stage+'.log')))
 return cmd
def ports(text,module):
 header=re.sub(r'//[^\n]*','',text.split('module '+module+'(',1)[1].split(');',1)[0]);result=[];direction=None;width=''
 for entry in header.split(','):
  entry=entry.strip();m=re.fullmatch(r'(input|output)\s*(\[[^\]]+\])?\s*(\w+)',entry)
  if m:direction,width,name=m.groups();width=width or ''
  else:assert direction and re.fullmatch(r'\w+',entry),entry;name=entry
  result.append((direction,width,name))
 return result
for label,depths,p2p in [('normal',[65,128,257],False),('p2p',[3,5,8],True)]:
 out=w/'full-engine-rtl'/label;out.mkdir(parents=True,exist_ok=True);commands=[];page=1 if p2p else 64;rings=[1<<(d-1).bit_length() for d in depths];goals=[ring+128 if not p2p else 70+17*i for i,ring in enumerate(rings)]
 commands.append(run([r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-fabric-test',out,','.join(map(str,depths)),int(p2p),64,4],out,'generate'))
 commands.append(run([r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test',out/'native.mlir',out/'native.sv'],out,'emit'))
 source=w/'full-engine-reference'/label/'FPGAManagedStreamsReference.v';sp=ports(source.read_text(),'FPGAManagedStreamsReference');np=ports((out/'native.sv').read_text(),'NativeFabricWrapper')
 def normalize(name):
  if name=='hostClock':return 'clock'
  if name=='hostReset':return 'reset'
  if name.startswith('inject_'):return name.replace('inject_','sources_',1)
  if name.startswith('fpga_stream_ctrl_'):return name.replace('fpga_stream_ctrl_','ctrl_ctrl_',1)
  if name.startswith('fpga_managed_'):return name.replace('fpga_managed_','mem_',1)
  raise AssertionError(name)
 nm={normalize(name):(d,width,name) for d,width,name in np};sm={name:(d,width) for d,width,name in sp}
 assert set(nm)<=set(sm),(set(nm)-set(sm))
 for norm,(d,width,name) in nm.items():assert sm[norm]==(d,width),(norm,sm[norm],(d,width))
 extras=set(sm)-set(nm)
 assert all(name.startswith('ctrl_ctrl_') and ('user' in name or 'region' in name or name=='ctrl_ctrl_w_bits_id') for name in extras),extras
 lines=['''module tb;
 logic clock=0,reset=1;logic[31:0] rng=32'h1279b6a3;
 integer cycles=0,checks=0,ctrlB=0,ctrlR=0;logic[31:0] lastRead;
 bit generating=0,sourceHold[0:2];integer produced[0:2],written[0:2],addresses[0:2],responses[0:2],issued[0:2],goal[0:2],maxPending[0:2];
 integer awSource[0:8191],awLeft[0:8191],awRead=0,awWrite=0,bSource[0:8191],bRead=0,bWrite=0;
 bit responseActive=0;integer responseSource=0;bit awTake,wTake,bTake,sourceTake[0:2],ctrlAWTake,ctrlWTake,ctrlBTake,ctrlARTake,ctrlRTake;integer owner,length;
 ''']
 for direction,width,name in sp:
  if name in ['clock','reset']:continue
  lines.append(f'logic {width} {name}=0;' if direction=='input' else f'wire {width} g_{name};')
 for direction,width,name in np:
  if direction=='output':lines.append(f'wire {width} n_{name};')
 lines.append('FPGAManagedStreamsReference golden('+','.join(f'.{name}({name if direction=="input" else "g_"+name})' for direction,width,name in sp)+');')
 lines.append('NativeFabricWrapper native('+','.join(f'.{name}({normalize(name) if direction=="input" else "n_"+name})' for direction,width,name in np)+');')
 lines.append('''task tick;begin
 rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};ctrl_ctrl_b_ready=(cycles%7>=2);ctrl_ctrl_r_ready=(cycles%11>=3);
 mem_aw_ready=rng[0]&&(awWrite-awRead<32);mem_w_ready=rng[3]&&(awWrite>awRead);
 if(!reset&&!responseActive&&bWrite>bRead&&(cycles%1703>1400)&&rng[6])begin responseActive=1;responseSource=bSource[bRead];end
 mem_b_valid=!reset&&responseActive;mem_b_bits_id=2-responseSource;mem_b_bits_resp=0;
 mem_ar_ready=rng[2];mem_r_valid=0;
 ''')
 for i in range(3):lines.append(f'''if(reset)begin sources_{i}_valid=0;sourceHold[{i}]=0;end else if(!sourceHold[{i}])begin sources_{i}_valid=generating&&produced[{i}]<goal[{i}]&&rng[{i+8}];sources_{i}_bits=(512'({i+1})<<480)|512'(produced[{i}]);end''')
 lines.append('#1;')
 for direction,width,name in sp:
  if direction!='output':continue
  gate='g_'+name.split('_bits_',1)[0]+'_valid' if '_bits_' in name else '1'
  expected='n_'+nm[name][2] if name in nm else "'0"
  lines.append(f'if(({gate})&&g_{name}!=={expected})$fatal(1,"RTL compare {name} cycle=%0d g=%h n=%h",cycles,g_{name},{expected});checks++;')
 for i in range(3):lines.append(f'sourceTake[{i}]=sources_{i}_valid&&g_sources_{i}_ready;sourceHold[{i}]=sources_{i}_valid&&!g_sources_{i}_ready;')
 lines.append('''awTake=g_mem_aw_valid&&mem_aw_ready;wTake=g_mem_w_valid&&mem_w_ready;bTake=mem_b_valid&&g_mem_b_ready;
 if(!reset&&g_mem_ar_valid)$fatal(1,"unexpected stream read request");
 if(!reset&&awTake)begin
 owner=2-g_mem_aw_bits_id;length=g_mem_aw_bits_len+1;
 if(owner<0||owner>2)$fatal(1,"invalid physical ID");
 case(owner)
 ''')
 for i in range(3):lines.append(f'{i}:if(g_mem_aw_bits_addr!==64\'h{0x180000000+i*0x100000:x}+issued[{i}]%{rings[i]*64}||length>{page})$fatal(1,"stream{i} address/length");')
 lines.append('''endcase
 if(g_mem_aw_bits_size!=6||g_mem_aw_bits_burst!=1||g_mem_aw_bits_cache!=2||g_mem_aw_bits_prot!=0||g_mem_aw_bits_qos!=0||g_mem_aw_bits_lock!=0)$fatal(1,"fixed AXI metadata");
 awSource[awWrite]=owner;awLeft[awWrite]=length;awWrite++;addresses[owner]++;issued[owner]+=length*64;
 end
 if(!reset&&wTake)begin
 if(awRead>=awWrite)$fatal(1,"noncausal W");owner=awSource[awRead];
 if(g_mem_w_bits_data!==((512'(owner+1)<<480)|512'(written[owner]))||g_mem_w_bits_last!==(awLeft[awRead]==1)||g_mem_w_bits_strb!==64'hffffffffffffffff)$fatal(1,"data/order/last source=%0d word=%0d cycle=%0d",owner,written[owner],cycles);
 written[owner]++;awLeft[awRead]--;if(awLeft[awRead]==0)begin bSource[bWrite]=owner;bWrite++;awRead++;end
 end
 if(!reset&&bTake)begin if(bRead>=bWrite||responseSource!=bSource[bRead])$fatal(1,"noncausal B");responses[responseSource]++;bRead++;responseActive=0;end
 for(int i=0;i<3;i++)begin if(addresses[i]-responses[i]>maxPending[i])maxPending[i]=addresses[i]-responses[i];end
 ''')
 for i in range(3):lines.append(f'if(!reset&&sourceTake[{i}])produced[{i}]++;')
 lines.append('''ctrlAWTake=ctrl_ctrl_aw_valid&&g_ctrl_ctrl_aw_ready;ctrlWTake=ctrl_ctrl_w_valid&&g_ctrl_ctrl_w_ready;ctrlBTake=g_ctrl_ctrl_b_valid&&ctrl_ctrl_b_ready;ctrlARTake=ctrl_ctrl_ar_valid&&g_ctrl_ctrl_ar_ready;ctrlRTake=g_ctrl_ctrl_r_valid&&ctrl_ctrl_r_ready;
 if(ctrlRTake)lastRead=g_ctrl_ctrl_r_bits_data;if(ctrlBTake)ctrlB++;if(ctrlRTake)ctrlR++;
 clock=1;#1;clock=0;#1;cycles++;if(cycles>80000)$fatal(1,"full engine timeout AW=%0d Wdone=%0d B=%0d",awWrite,awRead,bRead);end endtask
 task wr(input integer word,input logic[31:0] value);bit a,d;integer target;begin
 target=ctrlB+1;a=0;d=0;ctrl_ctrl_aw_valid=1;ctrl_ctrl_w_valid=1;ctrl_ctrl_aw_bits_addr=256+4*word;ctrl_ctrl_aw_bits_id=word*13+7;ctrl_ctrl_w_bits_data=value;
 while(!a||!d)begin tick();if(ctrlAWTake)begin a=1;ctrl_ctrl_aw_valid=0;end if(ctrlWTake)begin d=1;ctrl_ctrl_w_valid=0;end end while(ctrlB<target)tick();end endtask
 task rd(input integer word,output logic[31:0] value);integer target;begin
 target=ctrlR+1;ctrl_ctrl_ar_valid=1;ctrl_ctrl_ar_bits_addr=256+4*word;ctrl_ctrl_ar_bits_id=word*17+11;do tick();while(!ctrlARTake);ctrl_ctrl_ar_valid=0;while(ctrlR<target)tick();value=lastRead;end endtask
 logic[31:0] value;integer totalWords=0,totalAW=0,totalB=0;
 initial begin
 for(int i=0;i<3;i++)begin produced[i]=0;written[i]=0;addresses[i]=0;responses[i]=0;issued[i]=0;maxPending[i]=0;sourceHold[i]=0;end
 for(int i=0;i<8;i++)tick();reset=0;
 ''')
 for i in range(3):lines.append(f'goal[{i}]={goals[i]};wr({7*i},1);wr({7*i+1},32\'h{0x80000000+i*0x100000:x});wr({7*i+4},1);')
 lines.append('generating=1;')
 cond='||'.join(f'produced[{i}]<goal[{i}]||written[{i}]<{goals[i] if p2p else rings[i]}||responses[{i}]<addresses[{i}]' for i in range(3));lines.append(f'while({cond})tick();for(int k=0;k<150;k++)tick();')
 if not p2p:
  for i in range(3):lines.append(f'rd({7*i+2},value);if(value!={rings[i]*64})$fatal(1,"stream{i} ring fill");wr({7*i+5},1);')
  lines.append('for(int k=0;k<20;k++)tick();')
  for i in range(3):lines.append(f'rd({7*i+6},value);if(value!=0)$fatal(1,"stream{i} premature zero-credit flush");')
  for i in range(3):lines.append(f'wr({7*i+3},4096);')
  lines.append('for(int k=0;k<250;k++)tick();')
  for i in range(3):lines.append(f'wr({7*i+3},4096);')
 else:
  for i in range(3):lines.append(f'wr({7*i+5},1);')
 lines.append('generating=0;')
 cond='||'.join(f'written[{i}]<goal[{i}]||responses[{i}]<addresses[{i}]' for i in range(3));lines.append(f'while({cond})tick();for(int k=0;k<150;k++)tick();')
 for i in range(3):lines.append(f'''rd({7*i+6},value);if(value!=1)$fatal(1,"stream{i} flush incomplete");rd({7*i+2},value);if(value!={0 if p2p else rings[i]*64})$fatal(1,"stream{i} final credits");
 if(produced[{i}]!=written[{i}]||addresses[{i}]!=responses[{i}]||maxPending[{i}]<{depths[i]//page})$fatal(1,"stream{i} incomplete traffic/concurrency produced=%0d written=%0d pendingMax=%0d",produced[{i}],written[{i}],maxPending[{i}]);
 totalWords+=written[{i}];totalAW+=addresses[{i}];totalB+=responses[{i}];''')
 lines.append('''$display("{\\"cycles\\":%0d,\\"checks\\":%0d,\\"words\\":%0d,\\"aw\\":%0d,\\"b\\":%0d,\\"mmio_writes\\":%0d,\\"mmio_reads\\":%0d,\\"max_outstanding\\":[%0d,%0d,%0d]}",cycles,checks,totalWords,totalAW,totalB,ctrlB,ctrlR,maxPending[0],maxPending[1],maxPending[2]);$finish;end endmodule''')
 tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n');commands.append(run([r/'.conda-env/bin/verilator','--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',out/'obj',source,out/'native.sv',tb],out,'build'));commands.append(run([out/'obj/Vtb'],out,'run'));coverage=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0])
 row=dict(label=label,passed=True,scope=__doc__,coverage=coverage,extra_source_pins=sorted(extras),commands=commands,evidence_sha256={str(p):sha(p) for p in [source,tb,out/'native.mlir',out/'native.sv',w/'build-status.json',w/'full-engine-reference.json',w/'reference-scalac.json',Path(__file__)]});(out/'verification.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,coverage,flush=True)
(w/'full-engine-rtl-verification.json').write_text(json.dumps(dict(passed=all(x['passed'] for x in rows),scope=__doc__,rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

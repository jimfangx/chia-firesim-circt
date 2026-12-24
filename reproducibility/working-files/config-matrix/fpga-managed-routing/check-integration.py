"""Original HasWidgets+real stream engine versus fully routed native integration.

Non-stream oracle widgets and native banks are register-only fixtures using
production-validated word counts. This checks complete routing and the real
engine/MMIO/AXI path; it does not establish those bridges' runtime behavior.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');results=[]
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
for row in json.loads((w/'integration-generation.json').read_text())['cases']:
 label=row['label'];out=w/'integration'/label;source=out/'FPGAManagedControlReference.v';native=out/'native.sv';sp=ports(source.read_text(),'FPGAManagedControlReference');np=ports(native.read_text(),'NativeRoutingWrapper')
 def normalize(name):
  if name=='hostClock':return 'clock'
  if name=='hostReset':return 'reset'
  if name.startswith('inject_'):return name.replace('inject_','streams_',1)
  if name.startswith('fpga_managed_'):return name.replace('fpga_managed_','mem_',1)
  if name.startswith('ctrl_'):return name
  raise AssertionError(name)
 nm={normalize(name):(d,width,name) for d,width,name in np};sm={name:(d,width) for d,width,name in sp}
 assert set(nm)<=set(sm),(set(nm)-set(sm))
 for norm,(d,width,name) in nm.items():assert sm[norm]==(d,width),(norm,sm[norm],(d,width))
 extras=set(sm)-set(nm);assert all(name.startswith('ctrl_') and ('user' in name or 'region' in name or name=='ctrl_w_bits_id') for name in extras),extras
 regions=[(name,int(start),int(size)) for name,start,size in (line.split('\t') for line in (out/'native.regions.tsv').read_text().splitlines())];regionMap={name:(start,size) for name,start,size in regions};engineBase=regionMap['FPGAManagedStreamEngine_0'][0]
 assert engineBase==448 and regionMap['FPGAManagedStreamEngine_0'][1]==64
 banks=[(name,int(words)) for name,words in (line.split('\t') for line in (out/'registration.tsv').read_text().splitlines())];n=2;goals=[195,130];rings=[8192,8192];addr=row['address_bits'];idmask=(1<<row['id_bits'])-1;errorAddress=(1<<addr)-4 if addr<32 else 0xF0000000
 lines=['''module tb;logic clock=0,reset=1;logic[31:0] rng=32'h391762ab;
 integer cycles=0,checks=0,ctrlB=0,ctrlR=0;logic[31:0] lastRead;logic[1:0] lastBResp,lastRResp;integer lastBID,lastRID;
 bit generating=0,sourceHold[0:1];integer produced[0:1],written[0:1],addresses[0:1],responses[0:1],issued[0:1],goal[0:1];
 integer awSource[0:8191],awLeft[0:8191],awRead=0,awWrite=0,bSource[0:8191],bRead=0,bWrite=0;
 bit responseActive=0;integer responseSource=0;bit awTake,wTake,bTake,sourceTake[0:1],ctrlAWTake,ctrlWTake,ctrlBTake,ctrlARTake,ctrlRTake;integer owner,length;
 ''']
 for direction,width,name in sp:
  if name in ['clock','reset']:continue
  lines.append(f'logic {width} {name}=0;' if direction=='input' else f'wire {width} g_{name};')
 for direction,width,name in np:
  if direction=='output':lines.append(f'wire {width} n_{name};')
 lines.append('FPGAManagedControlReference golden('+','.join(f'.{name}({name if direction=="input" else "g_"+name})' for direction,width,name in sp)+');')
 lines.append('NativeRoutingWrapper native('+','.join(f'.{name}({normalize(name) if direction=="input" else "n_"+name})' for direction,width,name in np)+');')
 lines.append('''task tick;begin
 rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};ctrl_b_ready=(cycles%7>=2);ctrl_r_ready=(cycles%11>=3);
 mem_aw_ready=rng[0]&&(awWrite-awRead<32);mem_w_ready=rng[3]&&(awWrite>awRead);
 if(!reset&&!responseActive&&bWrite>bRead&&(cycles%311>210)&&rng[6])begin responseActive=1;responseSource=bSource[bRead];end
 mem_b_valid=!reset&&responseActive;mem_b_bits_id=1-responseSource;mem_b_bits_resp=0;mem_ar_ready=rng[2];mem_r_valid=0;
 ''')
 for i in range(n):lines.append(f'''if(reset)begin streams_{i}_valid=0;sourceHold[{i}]=0;end else if(!sourceHold[{i}])begin streams_{i}_valid=generating&&produced[{i}]<goal[{i}]&&rng[{i+8}];streams_{i}_bits=(512'({i+1})<<480)|512'(produced[{i}]);end''')
 lines.append('#1;')
 for direction,width,name in sp:
  if direction!='output':continue
  gate='g_'+name.split('_bits_',1)[0]+'_valid' if '_bits_' in name else '1';expected='n_'+nm[name][2] if name in nm else "'0"
  lines.append(f'if({gate})begin if(g_{name}!=={expected})$fatal(1,"RTL compare {name} cycle=%0d g=%h n=%h",cycles,g_{name},{expected});checks++;end')
 for i in range(n):lines.append(f'sourceTake[{i}]=streams_{i}_valid&&g_streams_{i}_ready;sourceHold[{i}]=streams_{i}_valid&&!g_streams_{i}_ready;')
 lines.append('''awTake=g_mem_aw_valid&&mem_aw_ready;wTake=g_mem_w_valid&&mem_w_ready;bTake=mem_b_valid&&g_mem_b_ready;
 if(!reset&&g_mem_ar_valid)$fatal(1,"unexpected stream read request");
 if(!reset&&awTake)begin owner=1-g_mem_aw_bits_id;length=g_mem_aw_bits_len+1;if(owner<0||owner>1)$fatal(1,"invalid physical source ID");case(owner)
 ''')
 for i in range(n):lines.append(f'{i}:if(g_mem_aw_bits_addr!==22\'h{0x40000+i*0x100000:x}+issued[{i}]%{rings[i]*64}||length>64)$fatal(1,"stream{i} address/length");')
 lines.append('''endcase
 if(g_mem_aw_bits_size!=6||g_mem_aw_bits_burst!=1||g_mem_aw_bits_cache!=2||g_mem_aw_bits_prot!=0||g_mem_aw_bits_qos!=0||g_mem_aw_bits_lock!=0)$fatal(1,"fixed AXI metadata");
 awSource[awWrite]=owner;awLeft[awWrite]=length;awWrite++;addresses[owner]++;issued[owner]+=length*64;end
 if(!reset&&wTake)begin if(awRead>=awWrite)$fatal(1,"noncausal physical W");owner=awSource[awRead];
 if(g_mem_w_bits_data!==((512'(owner+1)<<480)|512'(written[owner]))||g_mem_w_bits_last!==(awLeft[awRead]==1)||g_mem_w_bits_strb!==64'hffffffffffffffff)$fatal(1,"data/order/last source=%0d word=%0d cycle=%0d",owner,written[owner],cycles);
 written[owner]++;awLeft[awRead]--;if(awLeft[awRead]==0)begin bSource[bWrite]=owner;bWrite++;awRead++;end end
 if(!reset&&bTake)begin if(bRead>=bWrite||responseSource!=bSource[bRead])$fatal(1,"noncausal physical B");responses[responseSource]++;bRead++;responseActive=0;end
 ''')
 for i in range(n):lines.append(f'if(!reset&&sourceTake[{i}])produced[{i}]++;')
 lines.append('''ctrlAWTake=ctrl_aw_valid&&g_ctrl_aw_ready;ctrlWTake=ctrl_w_valid&&g_ctrl_w_ready;ctrlBTake=g_ctrl_b_valid&&ctrl_b_ready;ctrlARTake=ctrl_ar_valid&&g_ctrl_ar_ready;ctrlRTake=g_ctrl_r_valid&&ctrl_r_ready;
 if(ctrlRTake)begin lastRead=g_ctrl_r_bits_data;lastRID=g_ctrl_r_bits_id;lastRResp=g_ctrl_r_bits_resp;ctrlR++;end
 if(ctrlBTake)begin lastBID=g_ctrl_b_bits_id;lastBResp=g_ctrl_b_bits_resp;ctrlB++;end
 clock=1;#1;clock=0;#1;cycles++;if(cycles>80000)$fatal(1,"routed engine timeout AW=%0d Wdone=%0d B=%0d",awWrite,awRead,bRead);end endtask
 task wr(input integer address,input logic[31:0] value,input integer response);bit a,d;integer target,id;begin
 ''')
 lines.append(f'target=ctrlB+1;id=(address*13+7)&{idmask};a=0;d=0;ctrl_aw_valid=1;ctrl_w_valid=1;ctrl_aw_bits_addr=address;ctrl_aw_bits_id=id;ctrl_w_bits_data=value;ctrl_w_bits_last=1;ctrl_w_bits_strb=rng[3:0];ctrl_w_bits_id=rng;')
 lines.append('''while(!a||!d)begin tick();if(ctrlAWTake)begin a=1;ctrl_aw_valid=0;end if(ctrlWTake)begin d=1;ctrl_w_valid=0;end end
 while(ctrlB<target)tick();if(lastBResp!=response||lastBID!=id)$fatal(1,"MMIO B response/id address=%h",address);end endtask
 task rd(input integer address,input integer response,output logic[31:0] value);integer target,id;begin
 ''')
 lines.append(f'target=ctrlR+1;id=(address*17+11)&{idmask};ctrl_ar_valid=1;ctrl_ar_bits_addr=address;ctrl_ar_bits_id=id;')
 lines.append('''do tick();while(!ctrlARTake);ctrl_ar_valid=0;while(ctrlR<target)tick();value=lastRead;if(lastRResp!=response||lastRID!=id)$fatal(1,"MMIO R response/id address=%h",address);end endtask
 logic[31:0] value;integer totalWords=0,totalAW=0,totalB=0;initial begin
 for(int i=0;i<2;i++)begin produced[i]=0;written[i]=0;addresses[i]=0;responses[i]=0;issued[i]=0;sourceHold[i]=0;end
 for(int i=0;i<8;i++)tick();reset=0;
 ''')
 for bi,(bank,words) in enumerate(banks):
  start,size=regionMap[bank];lines.append(f'rd({start},0,value);if(value!=0)$fatal(1,"bank{bi} reset");')
  for word in range(words):
   value=0x70000000+bi*0x1000+word*13;lines.append(f'wr({start+word*4},32\'h{value:x},0);rd({start+word*4},0,value);if(value!==32\'h{value:x})$fatal(1,"bank{bi} word{word} allocation/storage");')
 lines.append(f'wr(32\'h{errorAddress:x},32\'h12345678,3);rd(32\'h{errorAddress:x},3,value);if(value!=0)$fatal(1,"error responder data");')
 for i in range(n):lines.append(f'goal[{i}]={goals[i]};wr({engineBase+28*i},0,0);wr({engineBase+28*i+4},32\'h{0x40000+i*0x100000:x},0);wr({engineBase+28*i+16},1,0);')
 lines.append('generating=1;')
 lines.append('while('+ '||'.join(f'produced[{i}]<goal[{i}]' for i in range(n))+')tick();generating=0;')
 for i in range(n):lines.append(f'wr({engineBase+28*i+20},1,0);')
 lines.append('while('+'||'.join(f'written[{i}]<goal[{i}]||responses[{i}]<addresses[{i}]' for i in range(n))+')tick();for(int k=0;k<150;k++)tick();')
 for i in range(n):lines.append(f'rd({engineBase+28*i+24},0,value);if(value!=1)$fatal(1,"stream{i} flush incomplete");rd({engineBase+28*i+8},0,value);if(value!={goals[i]*64})$fatal(1,"stream{i} available bytes");if(produced[{i}]!=written[{i}]||addresses[{i}]!=responses[{i}])$fatal(1,"stream{i} incomplete traffic");totalWords+=written[{i}];totalAW+=addresses[{i}];totalB+=responses[{i}];')
 lines.append('''$display("{\\"cycles\\":%0d,\\"checks\\":%0d,\\"words\\":%0d,\\"aw\\":%0d,\\"b\\":%0d,\\"mmio_writes\\":%0d,\\"mmio_reads\\":%0d}",cycles,checks,totalWords,totalAW,totalB,ctrlB,ctrlR);$finish;end endmodule''')
 tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n');commands=[];commands.append(run([r/'.conda-env/bin/verilator','--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',out/'obj',source,native,tb],out,'build'));commands.append(run([out/'obj/Vtb'],out,'run'));coverage=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0])
 proof=dict(label=label,passed=True,scope=__doc__,coverage=coverage,widgets=len(regions),register_only_words=sum(x[1] for x in banks),global_engine_base=engineBase,commands=commands,evidence_sha256={str(p):sha(p) for p in [source,native,tb,out/'native.mlir',out/'generation.json',Path(__file__)]});(out/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');results.append(proof);print(label,coverage,flush=True)
(w/'integration-verification.json').write_text(json.dumps(dict(passed=True,scope=__doc__,cases=results,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

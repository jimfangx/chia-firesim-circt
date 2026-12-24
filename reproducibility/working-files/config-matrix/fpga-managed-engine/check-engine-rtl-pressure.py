"""Shared original MCRFile and all controllers/queues; per-stream AXI seams only.

Source AXI4Xbar/AXI4Buffer instances are removed at explicit pre-buffer pins.
Original MMIO transport, register bank, controller and queue bodies are retained.
Native bindings consume pass-through bridge-source ports on a real top wrapper.
Physical cross-stream arbitration, ID indexing and platform CDC are not tested.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-engine';env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,out,stage):
 cmd=list(map(str,cmd))
 with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
 assert p.returncode==0,(stage,p.returncode,str(out/(stage+'.log')))
 return cmd
def ports(text,module):
 header=re.sub(r'//[^\n]*','',text.split('module '+module+'(',1)[1].split(');',1)[0]);result=[];direction=None;width=''
 for entry in header.split(','):
  entry=entry.strip();match=re.fullmatch(r'(input|output)\s*(\[[^\]]+\])?\s*(\w+)',entry)
  if match:direction,width,name=match.groups();width=width or ''
  else:assert direction and re.fullmatch(r'\w+',entry),entry;name=entry
  result.append((direction,width,name))
 return result
fields={'aw_valid':1,'aw_bits_addr':64,'aw_bits_len':8,'w_valid':1,'w_bits_data':512,'w_bits_last':1}
for label,depths,p2p in [('page-multiple',[65,128,257],False),('p2p-multiple',[3,5,8],True)]:
 out=w/'rtl-pressure'/label;out.mkdir(parents=True,exist_ok=True);commands=[];n=len(depths);page=1 if p2p else 64;rings=[1<<(d-1).bit_length() for d in depths];initial=[ring+2*page if not p2p else 70+17*i for i,ring in enumerate(rings)]
 commands.append(run([r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-engine-test',out,','.join(map(str,depths)),int(p2p)],out,'generate'))
 commands.append(run([r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test',out/'native.mlir',out/'native.sv'],out,'emit'))
 source=r/'.local/config-matrix/fpga-managed-streams/reference-stable'/label/'FPGAManagedStreamsReference.v';text=source.read_text();match=re.search(r'^module FPGAManagedStreamEngine\(.*?^endmodule',text,re.M|re.S);assert match;module=match[0];originalPorts=ports(module,'FPGAManagedStreamEngine');seams=[];assigns=[]
 for i in range(n):
  for field in ['aw_ready','w_ready','b_valid']:
   seams.append(f'input seam_{i}_{field}');assigns.append(f'assign axi4buf_auto_in_{i}_{field}=seam_{i}_{field};')
  for field,width in fields.items():
   name=f'axi4buf_auto_in_{i}_{field}';assert re.search(r'wire[^;]*\b'+name+r';',module),name
   seams.append('output '+('' if width==1 else f'[{width-1}:0] ')+f'seam_{i}_{field}');assigns.append(f'assign seam_{i}_{field}={name};')
 module=module.replace('module FPGAManagedStreamEngine(','module ReferenceEngine('+',\n'.join(seams)+',\n',1);removed=[]
 def remove(m):removed.append(dict(type=m[1],name=m[2],sha256=hashlib.sha256(m[0].encode()).hexdigest()));return '// recorded pre-buffer AXI verification seam'
 module=re.sub(r'^  (AXI4Xbar|AXI4Buffer) (\w+) \(.*?^  \);',remove,module,flags=re.M|re.S);assert len(removed)==2 and 'MCRFile crFile (' in module
 module=module.replace('endmodule','\n'+'\n'.join(assigns)+'\nendmodule');ref=out/'reference-seam.v';ref.write_text(text[:match.start()]+module+text[match.end():])
 (out/'seams.json').write_text(json.dumps(dict(scope=__doc__,source=str(source),source_sha256=sha(source),removed_transport_instances=removed,per_stream_variable_pins=list(fields),retained_mmio=True),indent=2)+'\n')
 nativePorts=ports((out/'native.sv').read_text(),'NativeFPGAStreamsWrapper');lines=['module tb;logic clock=0,reset=1;logic[31:0] rng=32\'h1279b6a3;integer cycles=0,checks=0,ctrlB=0,ctrlR=0;logic[31:0] lastRead;bit generating=0;logic[2:0] source_valid=0,aw_ready=0,w_ready=0,b_valid=0;logic[511:0] source_bits[0:2];integer produced[0:2],written[0:2],addresses[0:2],responses[0:2],pending[0:2],left[0:2],issued[0:2],goal[0:2],maxPending[0:2];bit sourceTake[0:2],awTake[0:2],wTake[0:2],bTake[0:2],ctrlAWTake,ctrlWTake,ctrlBTake,ctrlARTake,ctrlRTake;integer lens[0:2];logic[511:0] dataSample[0:2];bit lastSample[0:2];']
 ctrlInputs={name.removeprefix('io_'):(width,name) for direction,width,name in originalPorts if direction=='input' and name.startswith('io_ctrl_')}
 for name,(width,_) in ctrlInputs.items():lines.append(f'logic {width} {name}=0;')
 golden=['.clock(clock)','.reset(reset)']
 for direction,width,name in originalPorts:
  if name in ['clock','reset']:continue
  sm=re.fullmatch(r'streamsToHostCPU_(\d+)_(ready|valid|bits)',name)
  if name.startswith('io_ctrl_'):
   key=name.removeprefix('io_')
   if direction=='input':expr=key
   else:lines.append(f'wire {width} g_{key};');expr='g_'+key
  elif sm:
   i,field=sm.groups()
   if field=='ready':lines.append(f'wire g_source_{i}_ready;');expr=f'g_source_{i}_ready'
   else:expr=f'source_valid[{i}]' if field=='valid' else f'source_bits[{i}]'
  else:expr="'0" if direction=='input' else ''
  golden.append(f'.{name}({expr})')
 for i in range(n):
  for field in ['aw_ready','w_ready','b_valid']:golden.append(f'.seam_{i}_{field}({field}[{i}])')
  for field,width in fields.items():lines.append('wire '+('' if width==1 else f'[{width-1}:0] ')+f'g_{i}_{field};');golden.append(f'.seam_{i}_{field}(g_{i}_{field})')
 lines.append('ReferenceEngine golden('+','.join(golden)+');');connections=[]
 for direction,width,name in nativePorts:
  if direction=='output':lines.append(f'wire {width} n_{name};');expr='n_'+name
  elif name=='hostClock':expr='clock'
  elif name=='hostReset':expr='reset'
  elif name.startswith('inject_'):
   m=re.fullmatch(r'inject_(\d+)_(valid|bits)',name);assert m
   expr=f'source_valid[{m[1]}]' if m[2]=='valid' else f'source_bits[{m[1]}]'
  elif name.startswith('fpga_stream_ctrl_'):expr=name.removeprefix('fpga_stream_') if name.removeprefix('fpga_stream_') in ctrlInputs else "'0"
  elif name.startswith('fpga_stream_dma_'):
   m=re.fullmatch(r'fpga_stream_dma_(\d+)_(aw_ready|w_ready|b_valid|b_bits_id|b_bits_resp)',name);assert m,name
   expr=f'{m[2]}[{m[1]}]' if m[2] in ['aw_ready','w_ready','b_valid'] else "'0"
  else:expr="'0"
  connections.append(f'.{name}({expr})')
 lines.append('NativeFPGAStreamsWrapper native('+','.join(connections)+');')
 lines.append('task tick;begin rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};ctrl_b_ready=(cycles%7>=2);ctrl_r_ready=(cycles%11>=3);')
 for i in range(n):
  lines.append(f'''source_valid[{i}]=generating&&produced[{i}]<goal[{i}]&&rng[{i}+8];source_bits[{i}]=(512'({i}+1)<<480)|512'(produced[{i}]);
 aw_ready[{i}]=rng[{i}];w_ready[{i}]=rng[{i}+3];b_valid[{i}]=pending[{i}]>0&&(cycles%1703>1400)&&rng[{i}+6];''')
 lines.append('#1;')
 for direction,width,name in originalPorts:
  if direction!='output' or not name.startswith('io_ctrl_'):continue
  key=name.removeprefix('io_');gate='1'
  if key.startswith('ctrl_r_bits_'):gate='g_ctrl_r_valid'
  if key.startswith('ctrl_b_bits_'):gate='g_ctrl_b_valid'
  lines.append(f'if(({gate})&&g_{key}!==n_fpga_stream_{key})$fatal(1,"{key} mismatch cycle=%0d g=%h n=%h",cycles,g_{key},n_fpga_stream_{key});checks++;')
 for i in range(n):
  lines.append(f'if(g_source_{i}_ready!==n_inject_{i}_ready)$fatal(1,"stream{i} ready mismatch");checks++;')
  for field in fields:
   gate=f'g_{i}_aw_valid' if field.startswith('aw_bits') else f'g_{i}_w_valid' if field.startswith('w_bits') else '1'
   lines.append(f'if(({gate})&&g_{i}_{field}!==n_fpga_stream_dma_{i}_{field})$fatal(1,"stream{i} {field} mismatch cycle=%0d",cycles);checks++;')
  lines.append(f'''sourceTake[{i}]=source_valid[{i}]&&g_source_{i}_ready;awTake[{i}]=g_{i}_aw_valid&&aw_ready[{i}];wTake[{i}]=g_{i}_w_valid&&w_ready[{i}];bTake[{i}]=b_valid[{i}];lens[{i}]=g_{i}_aw_bits_len;dataSample[{i}]=g_{i}_w_bits_data;lastSample[{i}]=g_{i}_w_bits_last;
 if(!reset&&awTake[{i}])begin
 if(g_{i}_aw_bits_addr!==64'h{0x180000000+i*0x100000:x}+(issued[{i}]%{rings[i]*64})||g_{i}_aw_bits_len>={page}||left[{i}]!=0)$fatal(1,"stream{i} address/length/order");
 if(n_fpga_stream_dma_{i}_aw_bits_id!=0||n_fpga_stream_dma_{i}_aw_bits_size!=6||n_fpga_stream_dma_{i}_aw_bits_burst!=1||n_fpga_stream_dma_{i}_aw_bits_cache!=2||n_fpga_stream_dma_{i}_aw_bits_prot!=0||n_fpga_stream_dma_{i}_aw_bits_qos!=0||n_fpga_stream_dma_{i}_aw_bits_lock!=0)$fatal(1,"stream{i} fixed AXI metadata");
 left[{i}]=lens[{i}]+1;issued[{i}]+=(lens[{i}]+1)*64;addresses[{i}]++;end
 if(!reset&&wTake[{i}])begin
 if(left[{i}]<=0||dataSample[{i}]!==((512'({i}+1)<<480)|512'(written[{i}]))||lastSample[{i}]!==(left[{i}]==1)||n_fpga_stream_dma_{i}_w_bits_strb!==64'hffffffffffffffff)$fatal(1,"stream{i} data/order/last");
 left[{i}]--;written[{i}]++;if(left[{i}]==0)pending[{i}]++;end
 if(!reset&&bTake[{i}])begin if(pending[{i}]<=0||n_fpga_stream_dma_{i}_b_ready!==1)$fatal(1,"noncausal stream{i} B");pending[{i}]--;responses[{i}]++;end
 if(addresses[{i}]-responses[{i}]>maxPending[{i}])maxPending[{i}]=addresses[{i}]-responses[{i}];if(addresses[{i}]-responses[{i}]>{depths[i]//page})$fatal(1,"stream{i} exceeded maxFlight");
 if(!reset&&sourceTake[{i}])produced[{i}]++;''')
 lines.append('''ctrlAWTake=ctrl_aw_valid&&g_ctrl_aw_ready;ctrlWTake=ctrl_w_valid&&g_ctrl_w_ready;ctrlBTake=g_ctrl_b_valid&&ctrl_b_ready;ctrlARTake=ctrl_ar_valid&&g_ctrl_ar_ready;ctrlRTake=g_ctrl_r_valid&&ctrl_r_ready;
 if(ctrlRTake)lastRead=g_ctrl_r_bits_data;if(ctrlBTake)ctrlB++;if(ctrlRTake)ctrlR++;
 clock=1;#1;clock=0;#1;cycles++;if(cycles>80000)$fatal(1,"engine timeout");end endtask
 task wr(input integer word,input logic[31:0] value);bit a,d;integer target;begin
 target=ctrlB+1;a=0;d=0;ctrl_aw_valid=1;ctrl_w_valid=1;ctrl_aw_bits_addr=256+4*word;ctrl_aw_bits_id=word*13+7;ctrl_w_bits_data=value;
 while(!a||!d)begin tick();if(ctrlAWTake)begin a=1;ctrl_aw_valid=0;end if(ctrlWTake)begin d=1;ctrl_w_valid=0;end end while(ctrlB<target)tick();end endtask
 task rd(input integer word,output logic[31:0] value);integer target;begin
 target=ctrlR+1;ctrl_ar_valid=1;ctrl_ar_bits_addr=256+4*word;ctrl_ar_bits_id=word*17+11;do tick();while(!ctrlARTake);ctrl_ar_valid=0;while(ctrlR<target)tick();value=lastRead;end endtask
 logic[31:0] value;integer totalWords=0,totalAW=0,totalB=0;
 initial begin
 for(int i=0;i<3;i++)begin produced[i]=0;written[i]=0;addresses[i]=0;responses[i]=0;pending[i]=0;left[i]=0;issued[i]=0;maxPending[i]=0;end
 for(int i=0;i<8;i++)tick();reset=0;
 ''')
 for i in range(n):lines.append(f'goal[{i}]={initial[i]};wr({7*i},1);wr({7*i+1},32\'h{0x80000000+i*0x100000:x});wr({7*i+4},1);')
 lines.append('generating=1;')
 cond='||'.join(f'produced[{i}]<goal[{i}]||written[{i}]<{initial[i] if p2p else rings[i]}||responses[{i}]<addresses[{i}]' for i in range(n));lines.append(f'while({cond})tick();for(int k=0;k<150;k++)tick();')
 if not p2p:
  for i in range(n):lines.append(f'rd({7*i+2},value);if(value!={rings[i]*64})$fatal(1,"stream{i} did not fill CPU ring");wr({7*i+5},1);')
  lines.append('for(int k=0;k<20;k++)tick();')
  for i in range(n):lines.append(f'rd({7*i+6},value);if(value!=0)$fatal(1,"stream{i} premature zero-credit flush");')
  for i in range(n):lines.append(f'wr({7*i+3},4096);')
  lines.append('for(int k=0;k<250;k++)tick();')
  for i in range(n):lines.append(f'wr({7*i+3},4096);')
 else:
  for i in range(n):lines.append(f'wr({7*i+5},1);')
 lines.append('generating=0;')
 cond='||'.join(f'written[{i}]<goal[{i}]||responses[{i}]<addresses[{i}]' for i in range(n));lines.append(f'while({cond})tick();for(int k=0;k<30;k++)tick();')
 for i in range(n):
  lines.append(f'''rd({7*i+6},value);if(value!=1)$fatal(1,"stream{i} flush incomplete");rd({7*i+2},value);if(value!={0 if p2p else rings[i]*64})$fatal(1,"stream{i} final credits");
 if(produced[{i}]!=written[{i}]||addresses[{i}]!=responses[{i}]||maxPending[{i}]<{depths[i]//page})$fatal(1,"stream{i} incomplete traffic/concurrency produced=%0d written=%0d pendingMax=%0d",produced[{i}],written[{i}],maxPending[{i}]);
 totalWords+=written[{i}];totalAW+=addresses[{i}];totalB+=responses[{i}];''')
 lines.append('''$display("{\\"cycles\\":%0d,\\"checks\\":%0d,\\"words\\":%0d,\\"aw\\":%0d,\\"b\\":%0d,\\"mmio_writes\\":%0d,\\"mmio_reads\\":%0d,\\"max_outstanding\\":[%0d,%0d,%0d]}",cycles,checks,totalWords,totalAW,totalB,ctrlB,ctrlR,maxPending[0],maxPending[1],maxPending[2]);$finish;end endmodule''')
 tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n');commands.append(run([r/'.conda-env/bin/verilator','--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',out/'obj',out/'native.sv',ref,tb],out,'build'));commands.append(run([out/'obj/Vtb'],out,'run'));coverage=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0])
 row=dict(label=label,passed=True,scope=__doc__,coverage=coverage,commands=commands,evidence_sha256={str(p):sha(p) for p in [source,ref,tb,out/'native.mlir',out/'native.sv',out/'seams.json',w/'build-status.json',Path(__file__)]});(out/'verification.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,coverage,flush=True)
(w/'rtl-pressure-verification.json').write_text(json.dumps(dict(passed=all(x['passed'] for x in rows),scope=__doc__,rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

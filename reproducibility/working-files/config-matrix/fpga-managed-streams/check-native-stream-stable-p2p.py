"""Compare the complete per-stream controller/queues at explicit transport seams.

The source engine is freshly elaborated from its complete Scala implementation.
Only AXI arbitration/buffering and MCRFile transport instances are removed; the
controller, MMIO registers, assertions and both queues remain source generated.
This does not validate platform wiring or cross-stream arbitration.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
root=Path.cwd();work=root/'.local/config-matrix/fpga-managed-streams';env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,out,stage):
 with (out/(stage+'.log')).open('w') as log:p=subprocess.run(list(map(str,cmd)),stdout=log,stderr=subprocess.STDOUT,env=env)
 if p.returncode:raise RuntimeError(f'{stage} failed {p.returncode}: {out/(stage+".log")}')
 return list(map(str,cmd))
def ports(text,module):
 header=text.split('module '+module+'(',1)[1].split(');',1)[0]
 header=re.sub(r'//[^\n]*','',header);result=[];direction=None;width=''
 for declaration in header.split(','):
  declaration=declaration.strip()
  m=re.fullmatch(r'(input|output)\s*(\[[^\]]+\])?\s*(\w+)',declaration)
  if m:direction,width,name=m.groups();width=width or ''
  else:
   assert direction and re.fullmatch(r'\w+',declaration),declaration
   name=declaration
  result.append((direction,width,name))
 return result
for label,depth,p2p in [('p2p-single',3,True),('p2p-depth2',2,True)]:
 out=work/'native-rtl-stable-p2p'/label;out.mkdir(parents=True,exist_ok=True);commands=[]
 commands.append(run([root/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-test',out/'native.mlir',depth,int(p2p)],out,'generate'))
 commands.append(run([root/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test',out/'native.mlir',out/'native.sv'],out,'emit'))
 source=work/'reference-stable'/label/'FPGAManagedStreamsReference.v';text=source.read_text();match=re.search(r'module FPGAManagedStreamEngine\(.*?\nendmodule',text,re.S);assert match
 module=match[0];originalPorts=ports(module,'FPGAManagedStreamEngine');seams=['input seam_aw_ready','input seam_w_ready','input seam_b_valid','input [6:0] seam_write_valid','input [31:0] seam_write_bits']
 axiFields={'aw_valid':1,'aw_bits_id':1,'aw_bits_addr':64,'aw_bits_len':8,'aw_bits_size':3,'aw_bits_burst':2,'aw_bits_cache':4,'aw_bits_prot':3,'aw_bits_qos':4,'aw_bits_lock':1,'w_valid':1,'w_bits_data':512,'w_bits_strb':64,'w_bits_last':1,'b_ready':1}
 seams += ['output '+('' if w==1 else f'[{w-1}:0] ')+f'seam_{n}' for n,w in axiFields.items()]
 seams += [f'output [31:0] seam_read_{i}' for i in range(7)]
 module=module.replace('module FPGAManagedStreamEngine(', 'module ReferenceStream('+',\n'.join(seams)+',\n',1)
 removed=[]
 def remove(m):removed.append(dict(type=m[1],name=m[2],sha256=hashlib.sha256(m[0].encode()).hexdigest()));return '// transport instance removed at recorded verification seam'
 module=re.sub(r'^  (AXI4Xbar|AXI4Buffer|MCRFile) (\w+) \(.*?^  \);',remove,module,flags=re.M|re.S)
 assert any(x['name']=='axi4buf' for x in removed) and any(x['name']=='crFile' for x in removed)
 constantMMIOReads={};axiPrefix=re.search(r'wire\s+toCPUNodeOut_aw_ready\s*=\s*(\w+)aw_ready',module)[1];assigns=[]
 for field in ['aw_ready','w_ready','b_valid']:assigns.append(f'assign {axiPrefix}{field}=seam_{field};')
 for field in axiFields:assigns.append(f'assign seam_{field}={axiPrefix}{field};')
 for i in range(7):
  readName=f'crFile_io_mcr_read_{i}_bits'
  if re.search(r'wire[^;]*\b'+readName+r';',module):readExpression=readName
  else:
   mcr=re.search(r'^module MCRFile\(.*?^endmodule',text,re.M|re.S)[0]
   constants={int(index,16):literal for index,literal in re.findall(r"\d+'h([0-9a-f]+) == rIndex \? (32'h[0-9a-f]+) :",mcr)}
   assert i in constants, f'unknown optimized MCR read{i}'
   readExpression=constants[i];constantMMIOReads[i]=dict(expression=readExpression,source_module_sha256=hashlib.sha256(mcr.encode()).hexdigest())
  assigns.append(f'assign seam_read_{i}={readExpression};')
  assigns.append(f'assign crFile_io_mcr_write_{i}_valid=seam_write_valid[{i}];')
  if re.search(r'wire.*\bcrFile_io_mcr_write_'+str(i)+r'_bits;',module):assigns.append(f'assign crFile_io_mcr_write_{i}_bits=seam_write_bits;')
 module=module.replace('endmodule','\n'+'\n'.join(assigns)+'\nendmodule')
 reference=text[:match.start()]+module+text[match.end():];ref=out/'reference-seam.v';ref.write_text(reference)
 (out/'seams.json').write_text(json.dumps(dict(source=str(source),source_sha256=sha(source),removed_transport_instances=removed,constant_mmio_reads=constantMMIOReads,scope=__doc__,source_controls_queues_unchanged=True),indent=2)+'\n')
 native=(out/'native.sv').read_text();nativePorts=ports(native,'FPGAStream')
 lines=['module tb;','logic clock=0,reset=1,stream_valid=0;logic[511:0] stream_bits=0;logic aw_ready=0,w_ready=0,b_valid=0;logic[6:0] write_valid=0;logic[31:0] write_bits=0;']
 lines += ['integer cycles=0,produced=0,written=0,addresses=0,responses=0,pendingB=0,rp=0,wp=0,beats[0:20000],issuedBytes=0,checks=0,awStalls=0,wStalls=0,creditWrites=0,partial=0,flushes=0;logic[31:0] rng=32\'h726493a1;bit prevAWStall=0,prevWStall=0;logic[63:0] savedAddr;logic[7:0] savedLen;logic[511:0] savedData;logic savedLast;']
 sourceConnections=['.clock(clock)','.reset(reset)','.seam_aw_ready(aw_ready)','.seam_w_ready(w_ready)','.seam_b_valid(b_valid)','.seam_write_valid(write_valid)','.seam_write_bits(write_bits)']
 for direction,width,name in originalPorts:
  if name in ['clock','reset']:continue
  expr=''
  if name=='streamsToHostCPU_0_valid':expr='stream_valid'
  elif name=='streamsToHostCPU_0_bits':expr='stream_bits'
  elif name=='streamsToHostCPU_0_ready':expr='g_stream_ready';lines.append('wire g_stream_ready;')
  elif direction=='input':expr="'0"
  sourceConnections.append(f'.{name}({expr})')
 for n,w in axiFields.items():
  lines += ['wire '+('' if w==1 else f'[{w-1}:0] ')+f'g_{n};']
  sourceConnections.append(f'.seam_{n}(g_{n})')
 for i in range(7):lines.append(f'wire[31:0] g_read_{i};');sourceConnections.append(f'.seam_read_{i}(g_read_{i})')
 lines.append('ReferenceStream golden('+','.join(sourceConnections)+');')
 connections=[]
 for direction,width,name in nativePorts:
  if direction=='input':
   expr={'clock':'clock','reset':'reset','stream_valid':'stream_valid','stream_bits':'stream_bits','aw_ready':'aw_ready','w_ready':'w_ready','b_valid':'b_valid'}.get(name,"'0")
   m=re.fullmatch(r'mcr_write_(\d+)_(valid|bits)',name)
   if m:expr=f'write_valid[{m[1]}]' if m[2]=='valid' else 'write_bits'
  else:lines.append(f'wire {width} n_{name};');expr='n_'+name
  connections.append(f'.{name}({expr})')
 lines.append('FPGAStream native('+','.join(connections)+');')
 for i in range(7):assert any(n==f'mcr_read_{i}_bits' for _,_,n in nativePorts)
 lines.append('task tick;bit at,wt,bt,st;begin #1;')
 lines.append('if(g_stream_ready!==n_stream_ready)$fatal(1,"stream ready mismatch cycle=%0d",cycles);checks++;')
 for n in axiFields:
  gate='1' if n in ['aw_valid','w_valid','b_ready'] else ('g_aw_valid' if n.startswith('aw_') else 'g_w_valid')
  lines.append(f'if(({gate})&&g_{n}!==n_{n})$fatal(1,"{n} mismatch cycle=%0d g=%h n=%h",cycles,g_{n},n_{n});checks++;')
 for i in range(7):lines.append(f'if(g_read_{i}!==n_mcr_read_{i}_bits)$fatal(1,"MMIO{i} mismatch cycle=%0d g=%h n=%h",cycles,g_read_{i},n_mcr_read_{i}_bits);checks++;')
 lines.append('''if(!reset)begin
 if(prevAWStall&&(!g_aw_valid||g_aw_bits_addr!==savedAddr||g_aw_bits_len!==savedLen))$fatal(1,"AXI AW changed under backpressure cycle=%0d oldlen=%0d newlen=%0d",cycles,savedLen,g_aw_bits_len);
 if(prevWStall&&(!g_w_valid||g_w_bits_data!==savedData||g_w_bits_last!==savedLast))$fatal(1,"AXI W changed under backpressure");
 end
 prevAWStall=!reset&&g_aw_valid&&!aw_ready;prevWStall=!reset&&g_w_valid&&!w_ready;savedAddr=g_aw_bits_addr;savedLen=g_aw_bits_len;savedData=g_w_bits_data;savedLast=g_w_bits_last;
 if(prevAWStall)awStalls++;if(prevWStall)wStalls++;
 at=g_aw_valid&&aw_ready;wt=g_w_valid&&w_ready;bt=b_valid&&g_b_ready;st=stream_valid&&g_stream_ready;
 if(!reset&&at)begin
 if(g_aw_bits_addr!==64'h180000000+(issuedBytes%RING_BYTES)||g_aw_bits_len>=PAGE_BEATS||g_aw_bits_size!=6||g_aw_bits_burst!=1||g_aw_bits_id!=0||g_aw_bits_cache!=2)$fatal(1,"AXI metadata violation cycle=%0d",cycles);
 beats[wp]=g_aw_bits_len+1;wp++;addresses++;issuedBytes+=(g_aw_bits_len+1)*64;if(g_aw_bits_len+1<PAGE_BEATS)partial++;
 end
 if(!reset&&wt)begin
 if(rp>=wp||beats[rp]<=0||g_w_bits_data!==512'(written)||g_w_bits_strb!==64'hffffffffffffffff||g_w_bits_last!==(beats[rp]==1))$fatal(1,"data/order/last violation cycle=%0d W=%0d",cycles,written);
 written++;beats[rp]--;if(beats[rp]==0)begin rp++;pendingB++;end
 end
 if(!reset&&bt)begin if(pendingB<=0)$fatal(1,"noncausal response");pendingB--;responses++;end
 if(!reset&&st)produced++;
 clock=1;#1;clock=0;#1;cycles++;
 end endtask
 task wr(input integer index,input logic[31:0] value);begin write_valid=7'(1<<index);write_bits=value;tick();write_valid=0;end endtask
 initial begin
 for(int i=0;i<8;i++)tick();reset=0;wr(0,1);wr(1,32'h80000000);wr(4,1);tick();
 if(!P2P)begin
 stream_valid=1;while(produced<5)begin stream_bits=512'(produced);tick();end stream_valid=0;
 wr(5,1);while(!g_aw_valid)tick();for(int i=0;i<4;i++)tick();
 if(g_aw_bits_len!=4)$fatal(1,"partial flush setup");
 stream_valid=1;for(int i=0;i<8;i++)begin stream_bits=512'(produced);tick();end stream_valid=0;
 wr(0,2);wr(1,32'h12340000);wr(0,1);wr(1,32'h80000000);
 if(g_aw_bits_addr!=64'h180000000||g_aw_bits_len!=4)$fatal(1,"request was not latched before AW stall");
 aw_ready=1;w_ready=1;while(written<5||responses<1)begin b_valid=pendingB>0;tick();end b_valid=0;
 wr(5,1);while(written<13||responses<2)begin b_valid=pendingB>0;tick();end b_valid=0;tick();
 if(g_read_6!=1)$fatal(1,"partial flush did not complete after acknowledgements");
 end
 for(int t=0;t<20000;t++)begin
 rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
 aw_ready=(rng[1:0]!=0);w_ready=(rng[3:2]!=0);b_valid=pendingB>0&&rng[5:4]!=0;
 stream_valid=(t<18000)&&(rng[7:6]!=0);stream_bits=512'(produced);write_valid=0;
 if(!P2P&&t%5==0&&g_read_2>=64&&g_read_3==0)begin write_valid=7'b0001000;write_bits=(g_read_2/64/2+1)*64;creditWrites++;end
 else if(t%97==0||t==18000)begin write_valid=7'b0100000;write_bits=1;flushes++;end
 tick();
 end
 if(produced!=written||addresses!=responses||pendingB!=0||g_read_6!=1||awStalls==0||wStalls==0||(!P2P&&(creditWrites==0||partial==0)))$fatal(1,"incomplete coverage produced=%0d written=%0d AW=%0d B=%0d flush=%0d partial=%0d",produced,written,addresses,responses,g_read_6,partial);
 $display("{\\"cycles\\":%0d,\\"checks\\":%0d,\\"produced\\":%0d,\\"written\\":%0d,\\"aw\\":%0d,\\"b\\":%0d,\\"aw_stalls\\":%0d,\\"w_stalls\\":%0d,\\"credit_writes\\":%0d,\\"partial_bursts\\":%0d,\\"flushes\\":%0d}",cycles,checks,produced,written,addresses,responses,awStalls,wStalls,creditWrites,partial,flushes);$finish;
 end endmodule'''.replace('RING_BYTES',str((1<<(depth-1).bit_length())*64)).replace('PAGE_BEATS',str(1 if p2p else 64)).replace('P2P',str(int(p2p))))
 tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n')
 commands.append(run([root/'.conda-env/bin/verilator','--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',out/'obj',out/'native.sv',ref,tb],out,'build'))
 commands.append(run([out/'obj/Vtb'],out,'run'))
 coverage=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0]);row=dict(label=label,passed=True,coverage=coverage,commands=commands,sha256={str(p):sha(p) for p in [source,ref,tb,out/'native.mlir',out/'native.sv',out/'seams.json',work/'reference-scalac-stable.json',work/'native-build-status.json',root/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-test',root/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test',Path(__file__)]});(out/'verification.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,coverage,flush=True)
(work/'native-rtl-stable-p2p-verification.json').write_text(json.dumps(dict(passed=all(r['passed'] for r in rows),scope=__doc__,rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

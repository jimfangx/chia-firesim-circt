"""Exercise the original configured CPU; test unlisted combinational paths.

This checks the exploratory contract against original RTL only. Native FAME
clock/token/reset equivalence is a separate requirement and is not claimed.
"""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import subprocess

root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox';out=work/'rtl-sensitivity';out.mkdir(exist_ok=True)
contract=json.loads((work/'experimental-contract.json').read_text())['modules'][0]
original=root/'.local/config-matrix/multi-fased-ddr-mmio/next-boundaries/cva6/elaboration/result.json'
source=Path(json.loads(original.read_text())['command'][-1])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(source)==contract['source_sha256']
inputs=[p for p in contract['ports'] if p['direction']=='input'];outputs=[p for p in contract['ports'] if p['direction']=='output']
paths={p['port']:set(n for r in p['ranges'] for n in r['inputs']) for p in contract['outputs']}
lines=['module tb;','integer cycle=0,retired=0,reads=0,writes=0,readBeats=0,checks=0,readStalls=0;int unsigned seed=32\'h17c9ed35;',
 'function automatic int unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction']
for port in inputs+outputs:
 width=port['width'];kind='logic' if port['direction']=='input' else 'wire';lines.append(f'{kind} [{width-1}:0] {port["name"]}'+('=0;' if kind=='logic' else ';'))
for port in outputs:lines.append(f'logic [{port["width"]-1}:0] saved_{port["name"]};')
for port in inputs:
 if port['name'] not in ['clk_i','rst_ni']:lines.append(f'logic [{port["width"]-1}:0] saved_{port["name"]};')
parameters=','.join(f'.{p["name"]}(64\'h{int(p["value"]):016x})' for p in contract['parameters'])
lines.append('CVA6CoreBlackbox #('+parameters+') dut('+','.join(f'.{p["name"]}({p["name"]})' for p in contract['ports'])+');')
lines += [
 'logic[63:0] memory[0:16383],readAddress=0,readWord=0,writeAddress=0,wdata[0:63];logic[7:0] wstrb[0:63];',
 'integer readLeft=0,readSize=0,readID=0,readDelay=0,writeID=0,writeSize=0,writeLength=0,wcount=0;',
 'logic[63:0] sampledARAddr,sampledAWAddr,sampledWData;int sampledARLen,sampledARSize,sampledARID,sampledAWLen,sampledAWSize,sampledAWID;logic[7:0] sampledWStrb;bit sampledWLast;',
 'bit rbusy=0,rvalid=0,awSeen=0,wlast=0,bvalid=0;bit arTake,awTake,wTake,rTake,bTake;',
 'initial begin for(int i=0;i<16384;i++)memory[i]=64\'h0000001300000013;',
 # AUIPC gets a positive 0x80000000 base on RV64 (LUI would sign extend).
 'memory[0]=64\'h0070011300000097;memory[1]=64\'h0800a1830820a023;memory[2]=64\'h0400809300118113;memory[3]=64\'h00000013ff1ff06f;',
 'boot_addr_i=64\'h80000000;hart_id_i=0;rst_ni=0;',
 'for(int n=0;n<12;n++)begin #1;clk_i=1;#1;clk_i=0;end rst_ni=1;',
 'for(cycle=0;cycle<6000;cycle++)begin',
 'axi_resp_i_ar_ready=!rbusy&&(rnd()%4!=0);axi_resp_i_aw_ready=!awSeen&&!bvalid&&(rnd()%4!=0);axi_resp_i_w_ready=!wlast&&!bvalid&&(rnd()%4!=0);',
 'if(rbusy&&!rvalid)begin if(readDelay==0)begin rvalid=1;readWord=memory[(readAddress>>3)&16383];end else readDelay--;end',
 'axi_resp_i_r_valid=rvalid;axi_resp_i_r_bits_data=readWord;axi_resp_i_r_bits_id=readID;axi_resp_i_r_bits_last=readLeft==1;axi_resp_i_r_bits_resp=0;axi_resp_i_r_bits_user=0;',
 'axi_resp_i_b_valid=bvalid;axi_resp_i_b_bits_id=writeID;axi_resp_i_b_bits_resp=0;axi_resp_i_b_bits_user=0;#1;',
 'if(trace_o[2])retired++;if(trace_o[186])retired++;',
 'arTake=axi_req_o_ar_valid&&axi_resp_i_ar_ready;awTake=axi_req_o_aw_valid&&axi_resp_i_aw_ready;wTake=axi_req_o_w_valid&&axi_resp_i_w_ready;rTake=rvalid&&axi_req_o_r_ready;bTake=bvalid&&axi_req_o_b_ready;',
 'sampledARAddr=axi_req_o_ar_bits_addr;sampledARLen=axi_req_o_ar_bits_len;sampledARSize=axi_req_o_ar_bits_size;sampledARID=axi_req_o_ar_bits_id;sampledAWAddr=axi_req_o_aw_bits_addr;sampledAWLen=axi_req_o_aw_bits_len;sampledAWSize=axi_req_o_aw_bits_size;sampledAWID=axi_req_o_aw_bits_id;sampledWData=axi_req_o_w_bits_data;sampledWStrb=axi_req_o_w_bits_strb;sampledWLast=axi_req_o_w_bits_last;',
 'readStalls+=rvalid&&!axi_req_o_r_ready;']
for port in outputs:lines.append(f'saved_{port["name"]}={port["name"]};')
for port in inputs:
 name=port['name']
 if name in ['clk_i','rst_ni']:continue
 lines += [f'saved_{name}={name};{name}=~{name};#1;']
 for output in outputs:
  other=output['name']
  if name not in paths[other]:lines.append(f'if({other}!==saved_{other})$fatal(1,"unlisted dependency cycle=%0d input={name} output={other}",cycle);checks++;')
 lines += [f'{name}=saved_{name};#1;']
lines += ['#1;clk_i=1;#1;clk_i=0;#1;',
 'if(arTake)begin if(rbusy)$fatal(1,"read queue overwrite");rbusy=1;readAddress=sampledARAddr;readLeft=sampledARLen+1;readSize=sampledARSize;readID=sampledARID;readDelay=rnd()%4;reads++;end',
 'if(rTake)begin rvalid=0;readLeft--;readBeats++;if(readLeft==0)rbusy=0;else begin readAddress+=64\'d1<<readSize;readDelay=rnd()%4;end end',
 'if(awTake)begin if(awSeen)$fatal(1,"write address overwrite");awSeen=1;writeAddress=sampledAWAddr;writeID=sampledAWID;writeSize=sampledAWSize;writeLength=sampledAWLen+1;end',
 'if(wTake)begin if(wcount>=64)$fatal(1,"write queue overflow");wdata[wcount]=sampledWData;wstrb[wcount]=sampledWStrb;wcount++;wlast=sampledWLast;end',
 'if(awSeen&&wlast&&!bvalid)begin if(wcount!=writeLength)$fatal(1,"write burst mismatch");for(int beat=0;beat<wcount;beat++)begin int word;word=((writeAddress+(64\'d1<<writeSize)*beat)>>3)&16383;for(int byteIndex=0;byteIndex<8;byteIndex++)if(wstrb[beat][byteIndex])memory[word][byteIndex*8+:8]=wdata[beat][byteIndex*8+:8];end bvalid=1;writes++;end',
 'if(bTake)begin bvalid=0;awSeen=0;wlast=0;wcount=0;end',
 'end',
 'if(reads<10||writes<3||retired<100||checks<100000)$fatal(1,"insufficient CPU/memory coverage reads=%0d writes=%0d retired=%0d checks=%0d",reads,writes,retired,checks);',
 '$display("{\\\"cycles\\\":%0d,\\\"retired\\\":%0d,\\\"reads\\\":%0d,\\\"writes\\\":%0d,\\\"read_beats\\\":%0d,\\\"checks\\\":%0d}",cycle,retired,reads,writes,readBeats,checks);$finish;end endmodule']
tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n')
environment=dict(os.environ);environment['PATH']=str(root/'.conda-env/bin')+':'+environment.get('PATH','')
commands=[[str(root/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-Wno-BLKANDNBLK','-j','2','--top-module','tb','--Mdir',str(out/'obj'),str(source),str(tb)],[str(out/'obj/Vtb')]]
record=dict(passed=False,commands=commands,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope=__doc__)
for command,label in zip(commands,['build','run']):
 with (out/(label+'.log')).open('w') as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=environment)
 record[label+'_returncode']=result.returncode
 if result.returncode:break
else:
 record['coverage']=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0]);record['passed']=True
record['sha256']={str(p):sha(p) for p in [source,tb,work/'experimental-contract.json',Path(__file__),out/'build.log']+([out/'run.log'] if (out/'run.log').exists() else [])}
record['completed_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['passed'],record.get('coverage'),flush=True)

raise SystemExit(0 if record['passed'] else 1)

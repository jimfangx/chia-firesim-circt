"""Exercise original complete stream hardware through real MMIO and AXI.

Fill the CPU ring and the 128-beat outgoing queue, request a flush while the
ring has no credit, then return credit in two page-sized updates. A 65-beat
configured buffer rounds to the same 128-beat CPU ring as a128-beat buffer,
but the original flush counter is only seven bits wide in the65-beat case.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
root=Path.cwd();work=root/'.local/config-matrix/fpga-managed-streams';env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','');rows=[]
for label,expected in [('page-single',1),('page-multiple',0)]:
 source=work/'reference'/label/'FPGAManagedStreamsReference.v';out=work/'source-flush'/label;out.mkdir(parents=True,exist_ok=True)
 text=source.read_text();header=text.split('module FPGAManagedStreamsReference(',1)[1].split(');',1)[0];ports=re.findall(r'^\s*(input|output)\s*(\[[^\]]+\])?\s*(\w+)',header,re.M)
 lines=['module tb;','integer cycles=0,produced=0,written=0,awCount=0,bCount=0,ctrlBCount=0,ctrlRCount=0,burstLeft=0,burstID=0,sourceID=-1,phase=0;logic[31:0] lastRead;bit sourceEnable=0,writeBusy=0,response=0;', 'bit sourceTake,awTake,wTake,bTake,ctrlAWTake,ctrlWTake,ctrlARTake,ctrlBTake,ctrlRTake;integer sampledLen,sampledID;logic[511:0] sampledData;logic sampledLast;']
 for direction,width,name in ports:lines.append(('logic ' if direction=='input' else 'wire ')+width+' '+name+('=0;' if direction=='input' else ';'))
 lines.append('FPGAManagedStreamsReference dut('+','.join('.'+n+'('+n+')' for _,_,n in ports)+');')
 lines.append(r'''task tick;begin
 sources_0_valid=sourceEnable&&produced<256;sources_0_bits=produced;
 mem_aw_ready=!writeBusy&&!response;mem_w_ready=writeBusy;mem_b_valid=response;mem_b_bits_id=burstID;mem_b_bits_resp=0;
 #1;sourceTake=sources_0_valid&&sources_0_ready;awTake=mem_aw_valid&&mem_aw_ready;wTake=mem_w_valid&&mem_w_ready;bTake=mem_b_valid&&mem_b_ready;
 ctrlAWTake=ctrl_ctrl_aw_valid&&ctrl_ctrl_aw_ready;ctrlWTake=ctrl_ctrl_w_valid&&ctrl_ctrl_w_ready;ctrlARTake=ctrl_ctrl_ar_valid&&ctrl_ctrl_ar_ready;ctrlBTake=ctrl_ctrl_b_valid&&ctrl_ctrl_b_ready;ctrlRTake=ctrl_ctrl_r_valid&&ctrl_ctrl_r_ready;
 if(ctrlBTake&&ctrl_ctrl_b_bits_resp!=0)$fatal(1,"MMIO write error");if(ctrlRTake)begin if(ctrl_ctrl_r_bits_resp!=0)$fatal(1,"MMIO read error");lastRead=ctrl_ctrl_r_bits_data;end
 sampledLen=mem_aw_bits_len;sampledID=mem_aw_bits_id;sampledData=mem_w_bits_data;sampledLast=mem_w_bits_last;
 if(awTake&&awCount==2&&sampledLen==255&&$test$plusargs("expect-zero-credit"))begin
 if(produced!=256||written!=128||lastRead!=8192)$fatal(1,"unexpected zero-credit setup");
 $display("{\"zero_credit_burst\":true,\"aw_len\":255,\"produced\":%0d,\"written\":%0d,\"available\":%0d}",produced,written,lastRead);clock=1;#1;clock=0;#1;$finish;end
 if(awTake&&sourceID<0)sourceID=sampledID;
 if(awTake&&(mem_aw_bits_addr!==(64'h180000000+((awCount%2)*4096))||mem_aw_bits_size!=6||mem_aw_bits_burst!=1||sampledLen!=63||(sampledID!=sourceID)))$fatal(1,"bad AXI metadata count=%0d addr=%h expected=%h len=%0d size=%0d burst=%0d id=%0d",awCount,mem_aw_bits_addr,(64'h180000000+((awCount%2)*4096)),sampledLen,mem_aw_bits_size,mem_aw_bits_burst,sampledID);
 if(wTake&&(sampledData!==512'(written)||mem_w_bits_strb!==64'hffffffffffffffff||sampledLast!==(burstLeft==1)))$fatal(1,"bad stream data/order/last");
 if(mem_ar_valid)$fatal(1,"unexpected read request");
 clock=1;#1;clock=0;#1;cycles++;
 if(sourceTake)produced++;if(ctrlBTake)ctrlBCount++;if(ctrlRTake)ctrlRCount++;
 if(awTake)begin writeBusy=1;burstLeft=sampledLen+1;burstID=sampledID;awCount++;end
 if(wTake)begin written++;burstLeft--;if(burstLeft==0)begin writeBusy=0;response=1;end end
 if(bTake)begin response=0;bCount++;end
 if(cycles>30000)$fatal(1,"source timeout produced=%0d written=%0d AW=%0d B=%0d",produced,written,awCount,bCount);
 end endtask
 task writeReg(input integer word,input logic[31:0] data);integer target;bit a,w;begin
 target=ctrlBCount+1;a=0;w=0;ctrl_ctrl_aw_bits_addr=word*4;ctrl_ctrl_w_bits_data=data;ctrl_ctrl_aw_valid=1;ctrl_ctrl_w_valid=1;
 while(!a||!w)begin tick();if(ctrlAWTake)begin a=1;ctrl_ctrl_aw_valid=0;end if(ctrlWTake)begin w=1;ctrl_ctrl_w_valid=0;end end
 while(ctrlBCount<target)tick();end endtask
 task readReg(input integer word,output logic[31:0] data);integer target;begin
 target=ctrlRCount+1;ctrl_ctrl_ar_bits_addr=word*4;ctrl_ctrl_ar_valid=1;do tick();while(!ctrlARTake);ctrl_ctrl_ar_valid=0;
 while(ctrlRCount<target)tick();data=lastRead;end endtask
 logic[31:0] available,flushed;
 initial begin
 reset=1;ctrl_ctrl_b_ready=1;ctrl_ctrl_r_ready=1;ctrl_ctrl_aw_bits_size=2;ctrl_ctrl_ar_bits_size=2;ctrl_ctrl_aw_bits_burst=1;ctrl_ctrl_ar_bits_burst=1;ctrl_ctrl_w_bits_last=1;ctrl_ctrl_w_bits_strb=15;
 for(int i=0;i<8;i++)tick();reset=0;writeReg(0,1);writeReg(1,32'h80000000);writeReg(4,1);sourceEnable=1;
 while(produced<256||bCount<2)tick();for(int i=0;i<40;i++)tick();readReg(2,available);
 if(available!=8192||sources_0_ready!==0||awCount!=2||written!=128)$fatal(1,"did not fill both ring and local queue credits=%0d ready=%0d AW=%0d W=%0d",available,sources_0_ready,awCount,written);
 phase=1;writeReg(5,1);for(int i=0;i<10;i++)tick();readReg(6,flushed);if(flushed!=0)$fatal(1,"flush already complete before credit return");
 phase=2;writeReg(3,4096);while(bCount<3)tick();for(int i=0;i<16;i++)tick();readReg(2,available);if(available!=8192)$fatal(1,"first credit update lost");
 writeReg(3,4096);while(bCount<4)tick();for(int i=0;i<100;i++)tick();readReg(6,flushed);readReg(2,available);
 if(produced!=256||written!=256||awCount!=4||bCount!=4||available!=8192)$fatal(1,"incomplete source traffic");
 $display("{\"produced\":%0d,\"written\":%0d,\"aw\":%0d,\"b\":%0d,\"available\":%0d,\"flush_done\":%0d,\"cycles\":%0d}",produced,written,awCount,bCount,available,flushed,cycles);$finish;
 end endmodule''')
 tb=out/'tb.sv';tb.write_text('\n'.join(lines)+'\n');commands=[[str(root/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(out/'obj'),str(source),str(tb)],[str(out/'obj/Vtb')]+(['+expect-zero-credit'] if label=='page-single' else [])]
 record=dict(label=label,expected_flush_done=expected,commands=commands,passed=False)
 for cmd,stage in zip(commands,['build','run']):
  with (out/(stage+'.log')).open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
  record[stage+'_returncode']=r.returncode
  if r.returncode:break
 else:
  record['coverage']=json.loads(re.search(r'^\{.*\}$',(out/'run.log').read_text(),re.M)[0]);record['passed']=(record['coverage'].get('zero_credit_burst') is True and record['coverage']['aw_len']==255) if label=='page-single' else record['coverage']['flush_done']==expected
 record['sha256']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source,tb,Path(__file__)]};(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');rows.append(record);print(label,record['passed'],record.get('coverage'),flush=True)
(work/'source-flush-verification.json').write_text(json.dumps(dict(passed=all(r['passed'] for r in rows),original_bug_reproduced=all(r['passed'] for r in rows),rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert all(r['passed'] for r in rows)

from pathlib import Path
import datetime,hashlib,json,os,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-streams';out=w/'source-aw-stability';out.mkdir(exist_ok=True);base=w/'native-rtl/page-single';tb=(base/'tb.sv').read_text();a=tb.index(' initial begin\n');tb=tb[:a]+''' initial begin
 for(int i=0;i<8;i++)tick();reset=0;wr(0,1);wr(1,32'h80000000);wr(4,1);tick();
 stream_valid=1;while(produced<5)begin stream_bits=512'(produced);tick();end stream_valid=0;
 wr(5,1);while(!g_aw_valid)tick();for(int i=0;i<4;i++)tick();
 if(g_aw_bits_len!=4)$fatal(1,"bad partial flush setup");
 stream_valid=1;for(int i=0;i<8;i++)begin stream_bits=512'(produced);tick();end
 $fatal(1,"expected unstable AW was not reproduced");end endmodule
''';(out/'tb.sv').write_text(tb);env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');commands=[[str(r/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(out/'obj'),str(base/'native.sv'),str(base/'reference-seam.v'),str(out/'tb.sv')],[str(out/'obj/Vtb')]];record=dict(scope='Expected-failure probe for source partial-flush AXI AW stability at original pre-buffer controller boundary; complete control/queues retained.',commands=commands)
for stage,cmd in zip(['build','run'],commands):
 with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
 record[stage+'_returncode']=p.returncode
 if stage=='build':assert p.returncode==0
record['bug_reproduced']=record['run_returncode']!=0 and 'AXI AW changed under backpressure' in (out/'run.log').read_text();record['evidence_sha256']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [out/'tb.sv',out/'run.log',base/'reference-seam.v',base/'native.sv',Path(__file__)]};record['completed_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['commands','evidence_sha256']},indent=2));assert record['bug_reproduced']

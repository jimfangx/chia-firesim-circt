from pathlib import Path
import json,hashlib,shutil,subprocess,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-groundtest';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();ref=r/'.local/config-matrix/groundtest/tb.sv';shutil.copy2(ref,w/'tb.sv');assert sha(w/'tb.sv')==sha(ref);cmd=[str(r/'.conda-env/bin/verilator'),'--binary','--timing','--top-module','tb','--Mdir',str(w/'obj'),'-Wno-fatal','-j','2',str(w/'helper.sv'),str(w/'tb.sv')]
with (w/'rtl-build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert not p.returncode,(w/'rtl-build.log').read_text()[-2500:];binary=w/'obj/Vtb';h=sha(binary)
with (w/'rtl-replay.log').open('w') as log:p=subprocess.run([str(binary)],stdout=log,stderr=subprocess.STDOUT)
text=(w/'rtl-replay.log').read_text();assert not p.returncode and sha(binary)==h and 'PASS GroundTest RTL replay cycles=8000' in text,text;proof={'passed':True,'build_command':cmd,'run_command':[str(binary)],'binary_sha256':h,'binary_preserved':True,'tb_sha256':sha(w/'tb.sv'),'rtl_sha256':sha(w/'helper.sv'),'cycles':8000,'log_sha256':sha(w/'rtl-replay.log'),'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'rtl-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print(text,flush=True)

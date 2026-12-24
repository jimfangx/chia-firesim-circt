from pathlib import Path
import datetime,hashlib,json,os,subprocess,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-engine';src=r/'sims/firesim/sim/goldengate-circt';archive=w/'build-history'/datetime.datetime.now(datetime.timezone.utc).strftime('%H%M%S');archive.mkdir(parents=True)
for name in ['build.log','build-status.json','ctest.log','ctest-status.json','ctest-detail.log']:
 p=w/name
 if p.exists():shutil.copy2(p,archive/name)
paths=[src/p for p in ['CMakeLists.txt','include/goldengate/RegisterBankAXI.h','include/goldengate/FPGAManagedStreamEngine.h','lib/Transforms/FPGAManagedStreamEngine.cpp','lib/Transforms/ClockBridgeControl.cpp','lib/Transforms/FPGAManagedStream.cpp','test/Transforms/FPGAManagedStreamEngineTest.cpp']];hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};cmd=[str(r/'.conda-env/bin/cmake'),'--build',str(r/'.local/goldengate-circt-tests'),'--target','goldengate-fpga-managed-stream-engine-test','goldengate-fpga-managed-stream-test','goldengate-autocounter-bridge-test','--','-j','2'];env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':/opt/Xilinx/2025.2/Vitis/bin:'+env.get('PATH','')
with (w/'build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
after={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};(w/'build-status.json').write_text(json.dumps(dict(returncode=p.returncode,command=cmd,source_sha256=after,unchanged_during_build=after==hashes,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('build',p.returncode,'bound',after==hashes,flush=True)
if p.returncode:raise SystemExit(p.returncode)
cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(r/'.local/goldengate-circt-tests'),'--no-tests=error','--output-on-failure','-R','^goldengate-(fpga-managed-stream(-engine)?|autocounter-bridge)$']
with (w/'ctest.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(r/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log',w/'ctest-detail.log');(w/'ctest-status.json').write_text(json.dumps(dict(returncode=p.returncode,command=cmd,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print((w/'ctest.log').read_text(errors='replace'));raise SystemExit(p.returncode)

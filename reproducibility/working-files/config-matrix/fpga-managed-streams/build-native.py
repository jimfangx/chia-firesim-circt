from pathlib import Path
import datetime,hashlib,json,os,subprocess,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-streams';src=r/'sims/firesim/sim/goldengate-circt';stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%H%M%S');archive=w/'native-build-history'/stamp;archive.mkdir(parents=True)
for name in ['native-build.log','native-build-status.json','native-ctest.log','native-ctest-status.json','native-ctest-detail.log']:
 p=w/name
 if p.exists():shutil.copy2(p,archive/name)
paths=[src/'CMakeLists.txt',src/'include/goldengate/FPGAManagedStream.h',src/'lib/Transforms/FPGAManagedStream.cpp',src/'test/Transforms/FPGAManagedStreamTest.cpp'];before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};cmd=[str(r/'.conda-env/bin/cmake'),'--build',str(r/'.local/goldengate-circt-tests'),'--target','goldengate-fpga-managed-stream-test','--','-j','2'];env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':/opt/Xilinx/2025.2/Vitis/bin:'+env.get('PATH','')
with (w/'native-build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
after={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};(w/'native-build-status.json').write_text(json.dumps(dict(returncode=p.returncode,command=cmd,source_sha256=after,unchanged_during_build=before==after,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('Native build',p.returncode,'source binding',before==after,flush=True)
if p.returncode:raise SystemExit(p.returncode)
cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(r/'.local/goldengate-circt-tests'),'--no-tests=error','--output-on-failure','-R','^goldengate-fpga-managed-stream$']
with (w/'native-ctest.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(r/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log',w/'native-ctest-detail.log');(w/'native-ctest-status.json').write_text(json.dumps(dict(returncode=p.returncode,command=cmd,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print((w/'native-ctest.log').read_text(errors='replace'));raise SystemExit(p.returncode)

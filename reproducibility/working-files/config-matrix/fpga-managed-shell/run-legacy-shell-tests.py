from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert build['returncode']==0 and build['unchanged_during_build']
cmd=[str(r/'.conda-env/bin/cmake'),'--build',str(b),'--target','goldengate-fpga-top-shell-test','goldengate-loadmem-header-test','--parallel','2'];main=sha(b/'goldengate-circt')
with (w/'legacy-build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'legacy-build.log').read_text()[-3000:];results={}
for name in ['fpga-top-shell','loadmem-header']:
 binary=b/('goldengate-'+name+'-test');digest=sha(binary);command=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'--no-tests=error','-R','^goldengate-'+name+'$','--output-on-failure'];log=w/(name+'-ctest.log')
 with log.open('w') as out:p=subprocess.run(command,stdout=out,stderr=subprocess.STDOUT)
 last=w/(name+'-LastTest.log');shutil.copy2(b/'Testing/Temporary/LastTest.log',last);results[name]=dict(command=command,returncode=p.returncode,binary_sha256=digest,binary_preserved=sha(binary)==digest,log_sha256=sha(log),last_test_sha256=sha(last));print(log.read_text(),flush=True);assert p.returncode==0 and sha(binary)==digest
assert all(sha(p)==h for p,h in build['source_sha256'].items());assert sha(b/'goldengate-circt')==main
(w/'ctest-status.json').write_text(json.dumps(dict(passed=True,completed=2,expected=2,build_command=cmd,build_returncode=0,compiler_preserved=True,compiler_sha256=main,results=results,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-routing';b=r/'.local/goldengate-circt-tests';build=json.loads((w/'cmake-build.json').read_text());assert build['returncode']==0 and build['unchanged_during_build'];cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'-R','^goldengate-control-catalog$','--output-on-failure','--no-tests=error','-j','1']
with (w/'ctest.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'ctest-detail.log').write_bytes((b/'Testing/Temporary/LastTest.log').read_bytes());log=(w/'ctest.log').read_text();print(log[-4000:],flush=True);assert p.returncode==0 and 'out of 1' in log
(w/'ctest-status.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,tests=1,binary_sha256=build['binary_sha256'],log_sha256=hashlib.sha256((w/'ctest.log').read_bytes()).hexdigest(),detail_sha256=hashlib.sha256((w/'ctest-detail.log').read_bytes()).hexdigest(),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

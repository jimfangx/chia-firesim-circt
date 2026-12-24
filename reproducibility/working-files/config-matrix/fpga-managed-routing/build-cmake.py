from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';source=r/'sims/firesim/sim/goldengate-circt';b=r/'.local/goldengate-circt-tests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=[p for p in source.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.cmake'] or p.name=='CMakeLists.txt')];before={str(p):sha(p) for p in paths};frozen=[b/'goldengate-print-binding-test',r/'.local/config-matrix/fpga-managed-catalog/check-production.py',r/'.local/config-matrix/fpga-managed-catalog/build-status.json',r/'.local/config-matrix/fpga-managed-catalog/ctest-status.json'];protected={str(p):sha(p) for p in frozen}
cmd=[str(r/'.conda-env/bin/cmake'),'--build',str(b),'--target','goldengate-circt','goldengate-fpga-managed-control-router-test','goldengate-fpga-managed-control-routing-test','goldengate-fpga-managed-stream-engine-test','goldengate-fpga-managed-stream-fabric-test','--parallel','2']
(w/'cmake-build-start.json').write_text(json.dumps(dict(command=cmd,source_sha256=before,protected_sha256=protected,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'cmake-build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
after={name:sha(name) for name in before};unchanged=before==after;preserved=all(sha(path)==digest for path,digest in protected.items());proof=dict(command=cmd,returncode=p.returncode,source_sha256=before,unchanged_during_build=unchanged,protected_artifacts_preserved=preserved,protected_sha256=protected,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
if p.returncode==0:proof['binary_sha256']={str(b/name):sha(b/name) for name in ['goldengate-circt','goldengate-fpga-managed-control-router-test','goldengate-fpga-managed-control-routing-test','goldengate-fpga-managed-stream-engine-test','goldengate-fpga-managed-stream-fabric-test']}
(w/'cmake-build.json').write_text(json.dumps(proof,indent=2)+'\n');print('CMake integration',p.returncode,'sources unchanged',unchanged,'active verifier protected',preserved,flush=True);assert p.returncode==0 and unchanged and preserved

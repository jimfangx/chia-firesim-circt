from pathlib import Path
import hashlib,json,datetime,subprocess
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2';s=r/'sims/firesim/sim/goldengate-circt';b=r/'.local/goldengate-circt-tests'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=[p for p in s.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.cmake'] or p.name=='CMakeLists.txt' or '/test/Inputs/VitisShim/' in str(p))]
before={str(p):sha(p) for p in paths};protected={str(p):sha(p) for p in [b/'goldengate-print-binding-test',r/'.classpath_cache/firechip.jar']}
cmd=[str(r/'.conda-env/bin/cmake'),'--build',str(b),'--target','goldengate-circt','goldengate-vitis-shim-test','goldengate-assertion-bridge-test','goldengate-autocounter-binding-test','--parallel','2']
start={'command':cmd,'source_sha256':before,'protected_sha256':protected,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'cmake-build-start.json').write_text(json.dumps(start,indent=2)+'\n')
with (w/'cmake-build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof={**start,'returncode':p.returncode,'unchanged_during_build':all(sha(p)==h for p,h in before.items()),'protected_preserved':all(sha(p)==h for p,h in protected.items()),'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
if not p.returncode:proof['binary_sha256']={str(b/n):sha(b/n) for n in ['goldengate-circt','goldengate-vitis-shim-test','goldengate-assertion-bridge-test','goldengate-autocounter-binding-test']}
(w/'cmake-build.json').write_text(json.dumps(proof,indent=2)+'\n')
print('CMake',p.returncode,'frozen sources',proof['unchanged_during_build'],'protected artifacts',proof['protected_preserved'],flush=True)
if p.returncode:print((w/'cmake-build.log').read_text()[-5500:],flush=True)
assert not p.returncode and proof['unchanged_during_build'] and proof['protected_preserved']

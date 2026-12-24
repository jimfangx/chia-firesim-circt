from pathlib import Path
import json,hashlib,subprocess,time,shutil
from datetime import datetime,timezone
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;src=root/'sims/firesim/sim/goldengate-circt';build=root/'.local/goldengate-circt-tests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(n,d):(out/n).write_text(json.dumps(d,indent=2)+'\n')
manifest=json.loads((out/'source-after.json').read_text());assert all(sha(src/p)==h for p,h in manifest.items())
protected={str(root/'.classpath_cache/firechip.jar'):'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',str(build/'goldengate-print-binding-test'):'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(sha(p)==h for p,h in protected.items())
cmd=[str(root/'.conda-env/bin/cmake'),'--build',str(build),'--parallel','2','--target','goldengate-circt','goldengate-source-sink-wiring-test','goldengate-lower-types-targets-test']
r={'command':cmd,'source_sha256':manifest,'protected_sha256':protected,'started_utc':datetime.now(timezone.utc).isoformat()};put('build-start.json',r);start=time.monotonic()
with (out/'build.log').open('w') as log: p=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
r.update(returncode=p.returncode,seconds=round(time.monotonic()-start,3),completed_utc=datetime.now(timezone.utc).isoformat(),inputs_unchanged=all(sha(src/q)==h for q,h in manifest.items()),protected_preserved=all(sha(q)==h for q,h in protected.items()));put('build-result.json',r)
print('build terminal',p.returncode,r['seconds'],flush=True)
assert r['inputs_unchanged'] and r['protected_preserved']
if p.returncode:raise SystemExit(p.returncode)
binary=build/'goldengate-circt';h=sha(binary);dest=out/('goldengate-circt-'+h);shutil.copy2(binary,dest);put('compiler.json',{'path':str(dest),'sha256':h,'source_build_receipt':str(out/'build-result.json'),'source_build_receipt_sha256':sha(out/'build-result.json'),'scope':'Native passive-value source/sink routing with repeated sink fanout, CIRCT structured-field fallback, and unconditional instance-declaration hoisting before wiring. Original conditional input connections retained. Existing source-wiring1da8 and HLS668702 epochs archived; full original FPU and runtime validation pending.','full_matrix_complete':False})

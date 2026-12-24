from pathlib import Path
import hashlib,json,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests'
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
protected={str(root/'.classpath_cache/firechip.jar'):'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',str(build/'goldengate-print-binding-test'):'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(digest(p)==h for p,h in protected.items())
last=build/'Testing/Temporary/LastTest.log'
if last.exists():shutil.copy2(last,out/'LastTest.before-stream-tests.log')
command=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-(cpu-stream-catalog|cpu-stream-read|tracerv-stream-queue)$','--output-on-failure','--no-tests=error','-j','1']
with (out/'CTest.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(last,out/'LastTest.stream-tests.log');assert all(digest(p)==h for p,h in protected.items())
paths=[Path(__file__),out/'build-v2.log',out/'CTest.log',out/'LastTest.stream-tests.log']
for name in ['goldengate-cpu-stream-catalog-test','goldengate-cpu-stream-read-test','goldengate-tracerv-stream-queue-test']:paths.append(build/name)
for relative in ['lib/Transforms/CPUStreamRead.cpp','include/goldengate/CPUStreamRead.h','lib/Transforms/CospikeStreamQueue.cpp','include/goldengate/CospikeStreams.h','test/Transforms/CPUStreamCatalogTest.cpp','CMakeLists.txt']:paths.append(root/'sims/firesim/sim/goldengate-circt'/relative)
d=dict(status='passed_Cospike6144_queues_and_mixed_directional_stream_allocation_regressions' if r.returncode==0 else 'failed_stream_regressions',returncode=r.returncode,command=command,input_sha256={str(p):digest(p) for p in paths},protected_unchanged=protected,scope='Three serial focused native tests. Cospike-only and mixed NIC/TracerV/Cospike live queues, source order and incoming counts; inherited CPU read and TracerV FIFO behavior. Driver ABI/publication, production Cospike mapping and whole target/platform/option/runtime remain separate.',full_matrix_complete=False)
(out/'verification.json').write_text(json.dumps(d,indent=2)+'\n');print(d['status'],flush=True);raise SystemExit(r.returncode)

from pathlib import Path
import hashlib,json,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
protected={str(root/'.classpath_cache/firechip.jar'):'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',str(build/'goldengate-print-binding-test'):'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(D(p)==h for p,h in protected.items())
last=build/'Testing/Temporary/LastTest.log'
if last.exists():shutil.copy2(last,out/'LastTest.before-Cospike-boundary.log')
command=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-cospike-boundary$','--output-on-failure','--no-tests=error','-j','1']
with (out/'CTest.boundary.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
if last.exists():shutil.copy2(last,out/'LastTest.Cospike-boundary.log')
assert all(D(p)==h for p,h in protected.items())
record=dict(status='passed_native_Cospike_boundary_IR_channels_multiplicity_and_atomic_rejection_tests' if r.returncode==0 else 'failed_native_Cospike_boundary_tests',returncode=r.returncode,command=command,protected_unchanged=protected,input_sha256={str(p):D(p) for p in [Path(__file__),out/'boundary-build-v2.log',out/'CTest.boundary.log',out/'LastTest.Cospike-boundary.log',build/'goldengate-cospike-boundary-test']},scope='Cospike boundary component only: four optional-data/multiplicity cases, all original bodies and nested targets retained, twelve atomic channel/clock/width/name rejection controls. Production queue/stream allocation/driver/native matrix integration remains separate.',full_matrix_complete=False)
(out/'boundary-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True);raise SystemExit(r.returncode)

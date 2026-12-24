from pathlib import Path
import hashlib,json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
protected={str(root/'.classpath_cache/firechip.jar'):'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',str(build/'goldengate-print-binding-test'):'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(D(p)==h for p,h in protected.items())
version=sys.argv[1];last=build/'Testing/Temporary/LastTest.log'
if last.exists():shutil.copy2(last,out/f'LastTest.before-{version}.log')
cmd=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-cospike-empty-control$','--output-on-failure','--no-tests=error','-j','1']
with (out/f'CTest-{version}.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
if last.exists():shutil.copy2(last,out/f'LastTest.{version}.log')
assert all(D(p)==h for p,h in protected.items())
source=root/'sims/firesim/sim/goldengate-circt'
files=[Path(__file__),out/f'CTest-{version}.log',out/f'LastTest.{version}.log',build/'goldengate-cospike-empty-control-test',source/'CMakeLists.txt',source/'include/goldengate/CospikeControl.h',source/'include/goldengate/RegisterBankAXIAdapter.h',source/'lib/Transforms/CospikeEmptyControl.cpp',source/'test/Transforms/CospikeEmptyControlTest.cpp']
record=dict(status='passed_empty_Cospike_control_primitive_geometry_state_invalids_and_atomic_rejections' if r.returncode==0 else 'failed_empty_Cospike_control_primitive',command=cmd,returncode=r.returncode,protected_unchanged=protected,input_sha256={str(p):D(p) for p in files},scope='Native source-shaped zero-register Cospike MCR transport construction at four supported control geometries, source2byte metadata, empty software-register vectors, captured-request flags and exact invalid observations; six atomic construction failures. No actual CPU/FPGA region binding, complete original target replay or matrix correctness pass inferred.',full_matrix_complete=False)
(out/f'focused-{version}.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status']);print((out/f'CTest-{version}.log').read_text());raise SystemExit(r.returncode)

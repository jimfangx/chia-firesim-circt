from pathlib import Path
import hashlib,json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
protected={str(root/'.classpath_cache/firechip.jar'):'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',str(build/'goldengate-print-binding-test'):'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(D(p)==h for p,h in protected.items())
version=sys.argv[1];last=build/'Testing/Temporary/LastTest.log'
if last.exists():shutil.copy2(last,out/f'LastTest.before-{version}.log')
cmd=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-control-address-decode$','--output-on-failure','--no-tests=error','-j','1']
with (out/f'CTest-{version}.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
if last.exists():shutil.copy2(last,out/f'LastTest.{version}.log')
assert all(D(p)==h for p,h in protected.items())
source=root/'sims/firesim/sim/goldengate-circt'
files=[Path(__file__),out/f'CTest-{version}.log',out/f'LastTest.{version}.log',build/'goldengate-control-address-decode-test',source/'CMakeLists.txt',source/'lib/Transforms/ControlAddressDecode.cpp',source/'test/Transforms/ControlAddressDecodeTest.cpp']
record=dict(status='passed_Cospike_shared_control_stream_count_allocation_and_order_regressions' if r.returncode==0 else 'failed_Cospike_shared_control_count_regressions',command=cmd,returncode=r.returncode,protected_unchanged=protected,input_sha256={str(p):D(p) for p in files},scope='Existing complete control address decoder/registry/native allocation tests plus four additional original-ABI Cospike/NIC/TracerV stream interleavings and sixteen negative allocation/name/constructor cases. Cospike introduces source count words only, no Cospike MMIO bank. Full original production target and consumers remain separate.',full_matrix_complete=False)
(out/f'focused-{version}.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status']);print((out/f'CTest-{version}.log').read_text());raise SystemExit(r.returncode)

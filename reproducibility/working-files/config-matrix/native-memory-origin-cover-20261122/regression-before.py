from pathlib import Path
import subprocess,json,hashlib,time,resource
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
pins={str(root/'sims/firesim/sim/goldengate-circt'/n):D(root/'sims/firesim/sim/goldengate-circt'/n) for n in ['lib/Support/SimulatorRTL.cpp','test/Support/SimulatorRTLTest.cpp']}
cmd=[str(root/'.conda-env/bin/cmake'),'--build',str(build),'--parallel','1','--target','goldengate-simulator-rtl-test']
with (out/'regression-before-build.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record={'input_sha256':pins,'build_command':cmd,'build_returncode':r.returncode}
(out/'regression-before.json').write_text(json.dumps(record,indent=2)+'\n')
assert r.returncode==0
cmd=[str(build/'goldengate-simulator-rtl-test'),str(root/'sims/firesim/sim/goldengate-circt/test/Support/SimulatorBoundary.mlir'),str(out/'before-boundary.sv')]
with (out/'regression-before.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(test_command=cmd,test_returncode=r.returncode,expected_original_rejection='native memory origin hierarchy is cyclic, unsupported or unreachable' in (out/'regression-before.log').read_text(),inputs_unchanged=all(D(p)==h for p,h in pins.items()))
(out/'regression-before.json').write_text(json.dumps(record,indent=2)+'\n')
assert record['inputs_unchanged'] and r.returncode!=0 and record['expected_original_rejection']
print('Original compiler rejected real unrelated cover-label case as expected',flush=True)

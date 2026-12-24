from pathlib import Path
import subprocess,json,hashlib,resource
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;resource.setrlimit(resource.RLIMIT_CORE,(0,0));binary=root/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test';D=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();pins={str(p):D(p) for p in [binary,out/'fixture.mlir',out/'source.fir',out/'source.anno.json',Path(__file__)]};cmd=[str(binary),str(out/'fixture.mlir'),str(out/'candidate/FireSim-generated.sv')]
with (out/'native-export.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert all(D(Path(p))==h for p,h in pins.items());(out/'native-export.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode,'input_sha256':pins},indent=2)+'\n');print('Header resource native fixture',r.returncode,flush=True);assert r.returncode==0,(out/'native-export.log').read_text(errors='replace')[:1500]

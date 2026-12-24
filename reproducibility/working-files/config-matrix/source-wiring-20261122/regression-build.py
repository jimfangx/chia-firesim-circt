from pathlib import Path
import json,hashlib,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;src=root/'sims/firesim/sim/goldengate-circt';build=root/'.local/goldengate-circt-tests';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins=json.loads((out/'source-after.json').read_text());assert all(D(src/f)==h for f,h in pins.items())
cmd=[str(root/'.conda-env/bin/cmake'),'--build',str(build),'--parallel','2','--target','goldengate-global-reset-wiring-test','goldengate-host-clock-wiring-test','goldengate-trigger-wiring-test','goldengate-comb-dependency-test']
with (out/'regression-build.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert all(D(src/f)==h for f,h in pins.items());(out/'regression-build-result.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode,'inputs_unchanged':True},indent=2)+'\n');print('Native shared wiring regression targets rebuilt',r.returncode,flush=True);raise SystemExit(r.returncode)

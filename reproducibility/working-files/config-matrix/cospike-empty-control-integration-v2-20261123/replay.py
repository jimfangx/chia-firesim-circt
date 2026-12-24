from pathlib import Path
import subprocess,json
out=Path(__file__).resolve().parent;root=Path('/scratch/jfx/fsim-circt')
load=lambda p:json.loads(Path(p).read_text())
assert load(out/'build-result.json')['returncode']==0
assert load(out/'focused-v1.json')['returncode']==0
assert load(out/'probe-verification.json')['status'].startswith('passed_')
for platform in ['f2','vitis']:
 directory=out/platform
 with (directory/'run.log').open('w') as log:
  r=subprocess.run(['python3',str(directory/'run.py'),str(out/'compiler.json')],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,platform+' original Cospike replay failed'
 print(platform+' original Cospike full native/SDK/resources/RTL passed',flush=True)

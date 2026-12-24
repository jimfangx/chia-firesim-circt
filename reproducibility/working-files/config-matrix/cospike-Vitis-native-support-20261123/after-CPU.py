from pathlib import Path
import json,subprocess,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
while not (out/'focused-v1.json').exists():time.sleep(10)
assert json.loads((out/'focused-v1.json').read_text())['returncode']==0
f2=root/'.local/config-matrix/cospike-Vitis-F2-regression-20261123'
with (f2/'run.log').open('w') as log:r=subprocess.run(['python3',str(f2/'run.py'),str(out/'compiler.json')],cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
print('actual original Cospike F2 full native/SDK/resources/RTL recovery passed',flush=True)
with (out/'whole.log').open('w') as log:r=subprocess.run(['python3',str(out/'whole.py')],cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
print('four complete native/SDK/resource/fullRTL original product identity regressions passed',flush=True)

from pathlib import Path
import json,time,subprocess
out=Path(__file__).resolve().parent;root=Path('/scratch/jfx/fsim-circt')
while not (out/'vitis/verification.json').exists():time.sleep(10)
while True:
 d=json.loads((out/'vitis/verification.json').read_text())
 if d['status'].startswith('failed_'):raise RuntimeError(d['status'])
 if d['status'].startswith('passed_'):break
 time.sleep(10)
for platform in ['f2','vitis']:
 d=json.loads((out/platform/'verification.json').read_text());assert d['native_returncode']==d['SDK_returncode']==d['RTL_returncode']==0
with (out/'whole.log').open('w') as log:r=subprocess.run(['python3','-u',str(out/'whole.py')],cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
print('four complete non-Cospike product identity regressions with SDK/resources/fullRTL passed',flush=True)

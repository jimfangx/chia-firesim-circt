from pathlib import Path
import json,subprocess,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
receipt=out/'build-result.json'
while not receipt.exists():time.sleep(10)
assert json.loads(receipt.read_text())['returncode']==0
while not (out/'compiler.json').exists():time.sleep(1)
cmd=['python3',str(out/'focused.py'),'v1'];print('running',cmd,flush=True);rc=subprocess.run(cmd,cwd=root).returncode
assert rc==0
original=root/'.local/config-matrix/cospike-production-F2-v2-20261123'
print('running actual original BOOM F2 production native and consumers',flush=True)
with (original/'run.log').open('w') as log:rc=subprocess.run(['python3',str(original/'run.py'),str(out/'compiler.json')],cwd=root,stdout=log,stderr=subprocess.STDOUT).returncode
assert rc==0
assert json.loads((original/'verification.json').read_text())['status']=='passed_original_BOOM_Cospike_F2_native_SDK_resources_and_full_RTL'
print('original Cospike F2 complete native and consumers passed; running four whole-target regressions',flush=True)
with (out/'whole.log').open('w') as log:rc=subprocess.run(['python3',str(out/'whole.py')],cwd=root,stdout=log,stderr=subprocess.STDOUT).returncode
assert rc==0
print('original F2 Cospike support and four whole-target regression consumers passed',flush=True)

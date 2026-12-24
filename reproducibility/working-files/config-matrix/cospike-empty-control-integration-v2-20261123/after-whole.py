from pathlib import Path
import json,time,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;p=out/'whole-verification.json'
while True:
 if p.exists():
  d=json.loads(p.read_text())
  for case in d.get('cases',[]):
   for key,value in case.items():
    if key.endswith('returncode'):assert value==0,(case.get('name'),key,value)
  assert not d['status'].startswith('failed_'),d['status']
  if d['status']=='passed_four_complete_native_comparisons_resources_SDK_and_full_RTL_consumers':break
 time.sleep(10)
with (out/'independent-audit.log').open('w') as log:r=subprocess.run(['python3','-u',str(out/'audit.py')],cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
print('independent full source/native/control/SDK/resources/RTL audit passed',flush=True)

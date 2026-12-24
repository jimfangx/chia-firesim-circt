from pathlib import Path
import json,subprocess,time
out=Path(__file__).resolve().parent
while True:
 ready=False
 for p in out.glob('activation-*.json'):
  try:j=json.loads(p.read_text())
  except json.JSONDecodeError:continue
  if j.get('verified_rows')==24 and j['status']=='passed_finished_Tacit_counter_assertion_activation_SDK_and_resource_cells':ready=True
 if ready:break
 time.sleep(5)
with (out/'all24-audit.log').open('w') as log:r=subprocess.run(['python3',str(out/'verify-all24.py')],cwd='/scratch/jfx/fsim-circt',stdout=log,stderr=subprocess.STDOUT)
raise SystemExit(r.returncode)

from pathlib import Path
import json,subprocess,time
out=Path(__file__).resolve().parent
while True:
 try:j=json.loads((out/'all24-verification.json').read_text())
 except (FileNotFoundError,json.JSONDecodeError):time.sleep(5);continue
 assert j['status']=='passed_independent_all24_Tacit_counter_assertion_cells_native_SDK_resources_full_RTL_and_activation_audit'
 break
with (out/'memory360-launcher.log').open('w') as log:r=subprocess.run(['python3',str(out/'run-memory360.py')],cwd='/scratch/jfx/fsim-circt',stdout=log,stderr=subprocess.STDOUT)
raise SystemExit(r.returncode)

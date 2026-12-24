from pathlib import Path
import json,subprocess,time
out=Path(__file__).resolve().parent
while True:
 try:j=json.loads((out/'product-verification.json').read_text())
 except (FileNotFoundError,json.JSONDecodeError):time.sleep(5);continue
 if j['status']=='passed_all24_Tacit_counter_assertion_native_SDK_resources_full_RTL_consumers':break
 if j['status'].startswith('failed'):raise SystemExit(1)
 time.sleep(5)
for script,logname in [('verify-disabled.py','disabled-final.log'),('audit-activation.py','activation-final.log')]:
 with (out/logname).open('w') as log:r=subprocess.run(['python3',str(out/script)],cwd='/scratch/jfx/fsim-circt',stdout=log,stderr=subprocess.STDOUT)
 if r.returncode:raise SystemExit(r.returncode)

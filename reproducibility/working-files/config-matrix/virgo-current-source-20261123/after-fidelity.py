from pathlib import Path
import json,subprocess,time
out=Path(__file__).resolve().parent
while True:
 try:j=json.loads((out/'alias-hardware-verification.json').read_text())
 except (FileNotFoundError,json.JSONDecodeError):time.sleep(5);continue
 if j['status']=='passed_both_original_and_current_complete_Virgo_Radiance_alias_hardware_and_annotations':break
 time.sleep(5)
with (out/'native-launcher.log').open('w') as log:r=subprocess.run(['python3',str(out/'run-native.py')],cwd='/scratch/jfx/fsim-circt',stdout=log,stderr=subprocess.STDOUT)
raise SystemExit(r.returncode)

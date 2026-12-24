from pathlib import Path
import json,subprocess,time
w=Path('.local/config-matrix/multi-tsi')
while True:
 rows=[json.loads(p.read_text()) for p in (w/'initial-native/rows').glob('*/result.json')]
 if len(rows)==36:
  assert all(d['status']=='compiled' for d in rows);break
 time.sleep(5)
for name in ['verify-production.py','verify-response-wiring.py','aggregate-verification.py']:
 print(name,flush=True);subprocess.run(['python3',str(w/name)],check=True)

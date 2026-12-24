from pathlib import Path
import json,subprocess,time
out=Path(__file__).resolve().parent
while True:
 try:j=json.loads((out/'launch.json').read_text())
 except json.JSONDecodeError:time.sleep(5);continue
 if j['status']=='all_launchers_terminal_pending_actual_row_and_product_audits':break
 time.sleep(5)
assert j['all18_actual_rows_compiled']
with (out/'audit.log').open('w') as log:r=subprocess.run(['python3',str(out/'audit.py')],cwd='/scratch/jfx/fsim-circt',stdout=log,stderr=subprocess.STDOUT)
raise SystemExit(r.returncode)

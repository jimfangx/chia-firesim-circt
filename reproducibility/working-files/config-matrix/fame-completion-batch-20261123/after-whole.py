from pathlib import Path
import json
import subprocess
import time

out = Path(__file__).resolve().parent
while True:
    try:
        proof = json.loads((out / 'whole-verification.json').read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        time.sleep(5)
        continue
    if proof['status'].startswith('failed'):
        raise SystemExit(1)
    if proof['status'] == 'passed_four_complete_native_comparisons_resources_SDK_and_full_RTL_consumers':
        break
    time.sleep(5)
with (out / 'large64-launcher.log').open('w') as log:
    run = subprocess.run(['python3', str(out / 'large64.py')], cwd='/scratch/jfx/fsim-circt', stdout=log, stderr=subprocess.STDOUT)
raise SystemExit(run.returncode)

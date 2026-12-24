from pathlib import Path
import hashlib
import json
import subprocess
import time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
parentpath = out.parent / 'radiance-other-platform-products-20261123/verification.json'
while True:
    try:
        proof = json.loads(parentpath.read_text())
    except json.JSONDecodeError:
        time.sleep(5)
        continue
    if proof['status'].startswith('failed'):
        raise SystemExit(1)
    if proof['status'] == 'passed_snapshot_Radiance_platform_native_SDK_resources_and_full_RTL_consumers':
        break
    time.sleep(5)
for p, sha in proof['input_sha256'].items():
    assert hashlib.sha256(Path(p).read_bytes()).hexdigest() == sha
with (out / 'run.log').open('w') as log:
    run = subprocess.run(['python3', str(out / 'run.py')], cwd=root, stdout=log, stderr=subprocess.STDOUT)
raise SystemExit(run.returncode)

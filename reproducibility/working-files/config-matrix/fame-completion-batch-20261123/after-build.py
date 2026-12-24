from pathlib import Path
import json
import subprocess
import time

out = Path(__file__).resolve().parent
while not (out / 'compiler.json').exists():
    if (out / 'build-result.json').exists():
        assert json.loads((out / 'build-result.json').read_text())['returncode'] == 0
    time.sleep(5)
for script, logfile in [('focused.py', 'focused-launcher.log'), ('whole.py', 'whole-launcher.log')]:
    with (out / logfile).open('w') as log:
        run = subprocess.run(['python3', str(out / script)], cwd='/scratch/jfx/fsim-circt', stdout=log, stderr=subprocess.STDOUT)
    if run.returncode:
        raise SystemExit(run.returncode)

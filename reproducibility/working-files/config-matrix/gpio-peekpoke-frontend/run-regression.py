from pathlib import Path
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

command = json.loads((work / 'target-launch.json').read_text())['command']
command[command.index('--target') + 1] = 'chipyard.RocketConfig'
with (work / 'regression.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
matrix.write_json(work / 'regression-terminal.json', {'command': command, 'returncode': result.returncode})
print('Non-GPIO Rocket U250 regression', result.returncode, flush=True)
if result.returncode:
    print((work / 'regression.log').read_text()[-3000:])
assert result.returncode == 0

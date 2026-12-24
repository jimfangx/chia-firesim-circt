from pathlib import Path
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

build = json.loads((work / 'scalac.json').read_text())
assert build['returncode'] == 0
source = ROOT / 'generators/firechip/chip/src/test/scala/GPIOBridgeTest.scala'
classes = work / 'test-classes'
classes.mkdir(exist_ok=True)
base_command = build['command']
command = base_command[:base_command.index('-classpath')] + ['-classpath', str(work / 'frontend.jar'),
          next(x for x in base_command if x.startswith('-Xplugin:')), '-d', str(classes), str(source)]
with (work / 'test-scalac.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
print('GPIO test scalac', result.returncode, flush=True)
if result.returncode:
    print((work / 'test-scalac.log').read_text()[-4000:], flush=True)
    raise SystemExit(result.returncode)
rows = []
for label, args in [('parameters', ['parameters'])] + [(f'width{n}', ['emit', str(n), str(work / f'pin-model-{n}.fir')]) for n in (1, 4, 40)]:
    command = [base_command[0], '-Xmx2G', '-cp', str(classes) + ':' + str(work / 'frontend.jar'),
               'firechip.test.GPIOBridgeTest'] + args
    with (work / (label + '.log')).open('w') as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    print(label, result.returncode, flush=True)
    rows.append({'command': command, 'returncode': result.returncode})
    if result.returncode:
        print((work / (label + '.log')).read_text()[-5000:], flush=True)
        raise SystemExit(result.returncode)
matrix.write_json(work / 'test-runs.json', {'source_sha256': matrix.digest(source),
                  'frontend_sha256': matrix.digest(work / 'frontend.jar'), 'runs': rows})

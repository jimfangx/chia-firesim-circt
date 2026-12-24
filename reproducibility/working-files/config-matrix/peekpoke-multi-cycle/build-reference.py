from pathlib import Path
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

previous = ROOT / '.local/config-matrix/gpio-peekpoke-frontend'
original = json.loads((previous / 'source-reference.json').read_text())
command = original['compile_command'].copy()
classes = work / 'source-classes'
classes.mkdir(exist_ok=True)
command[command.index('-d') + 1] = str(classes)
with (work / 'source-compile.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
print('Observed original PeekPoke scalac', result.returncode, flush=True)
if result.returncode:
    print((work / 'source-compile.log').read_text()[-4000:])
    raise SystemExit(result.returncode)
runs = []
for case in ['gpio', 'wide-signed', 'reset-only']:
    output = work / ('source-' + case)
    output.mkdir(exist_ok=True)
    key = previous / ('source-reference-' + case) / 'key.json'
    run = [command[0], '-Xmx2G', '-cp', str(classes) + ':' + command[command.index('-classpath') + 1],
           'GeneratePeekPokeReference', str(key), str(output), '--observe']
    with (work / ('source-' + case + '.log')).open('w') as log:
        result = subprocess.run(run, stdout=log, stderr=subprocess.STDOUT)
    print('Observed source widget', case, result.returncode, flush=True)
    if result.returncode:
        print((work / ('source-' + case + '.log')).read_text()[-4500:])
        raise SystemExit(result.returncode)
    runs.append({'command': run, 'returncode': result.returncode, 'key_sha256': matrix.digest(key),
                 'products': {p.name: matrix.digest(p) for p in output.iterdir() if p.is_file()}})
matrix.write_json(work / 'source-reference.json', {'compile_command': command, 'runs': runs,
                  'sources': {str(p): matrix.digest(p) for p in [Path(command[-1]), Path(command[-2])]}})

from pathlib import Path
import copy
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

source = ROOT / 'automation/config_matrix/reference/PeekPokeReference.scala'
widget = ROOT / 'sims/firesim/sim/midas/src/main/scala/midas/widgets/PeekPokeIO.scala'
old = json.loads((ROOT / '.local/config-matrix/fpga-managed-control/reference-scalac.json').read_text())
classes = work / 'source-reference-classes'
classes.mkdir(exist_ok=True)
command = old['command'][:old['command'].index('-d') + 2]
command[command.index('-d') + 1] = str(classes)
command += [str(widget), str(source)]
with (work / 'source-reference-scalac.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
print('Original multi-port PeekPoke scalac', result.returncode, flush=True)
if result.returncode:
    print((work / 'source-reference-scalac.log').read_text()[-4000:])
    raise SystemExit(result.returncode)
graph_annotations = json.loads((work / 'pre-native-graph/post-fame-uart-control-all.json').read_text())
actual = next(a['widgetConstructorKey'] for a in graph_annotations
              if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule')
wide = {'maxChannelDecoupling': 5,
        'pokes': [{'name': 'reset', 'tpe': {'typeString': 'UInt'}, 'fieldWidth': 1},
                  {'name': 'wide_in', 'tpe': {'typeString': 'UInt'}, 'fieldWidth': 65},
                  {'name': 'signed_in', 'tpe': {'typeString': 'SInt'}, 'fieldWidth': 40}],
        'peeks': [{'name': 'wide_out', 'tpe': {'typeString': 'UInt'}, 'fieldWidth': 95},
                  {'name': 'signed_out', 'tpe': {'typeString': 'SInt'}, 'fieldWidth': 33}]}
reset = {'maxChannelDecoupling': 2,
         'pokes': [{'name': 'reset', 'tpe': {'typeString': 'UInt'}, 'fieldWidth': 1}], 'peeks': []}
runs = []
for label, key in [('gpio', actual), ('wide-signed', wide), ('reset-only', reset)]:
    directory = work / ('source-reference-' + label)
    directory.mkdir(exist_ok=True)
    matrix.write_json(directory / 'key.json', key)
    run = [command[0], '-Xmx2G', '-cp', str(classes) + ':' + command[command.index('-classpath') + 1],
           'GeneratePeekPokeReference', str(directory / 'key.json'), str(directory)]
    with (work / ('source-reference-' + label + '.log')).open('w') as log:
        result = subprocess.run(run, stdout=log, stderr=subprocess.STDOUT)
    print('Original multi-port PeekPoke', label, result.returncode, flush=True)
    if result.returncode:
        print((work / ('source-reference-' + label + '.log')).read_text()[-4000:])
        raise SystemExit(result.returncode)
    runs.append({'label': label, 'command': run, 'returncode': result.returncode,
                 'key_sha256': matrix.digest(directory / 'key.json'),
                 'products': {p.name: matrix.digest(p) for p in directory.iterdir() if p.is_file()}})
matrix.write_json(work / 'source-reference.json', {'passed': True, 'compile_command': command,
                  'source_sha256': {str(p): matrix.digest(p) for p in [source, widget]}, 'runs': runs})

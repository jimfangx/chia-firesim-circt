from pathlib import Path
import copy
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

parent = ROOT / '.local/config-matrix/hardware-eligibility-inventory-20261120/inventory.json'
manifest = json.loads(parent.read_text())
manifest['parent_inventory'] = {'path': str(parent), 'sha256': matrix.digest(parent)}
manifest['targets'] = [t for t in manifest['targets'] if t['name'] in
                       ['chipyard.GPIORocketConfig', 'chipyard.RocketConfig']]
assert len(manifest['targets']) == 2
manifest['sources'] = matrix.sources()[1]
manifest['frontend'] = str(work / 'frontend.jar')
manifest['frontend_sha256'] = matrix.digest(work / 'frontend.jar')
manifest['scope'] = ('GPIO frontend development inventory: two original target architectures. '
                     'GPIORocket explicitly replaces analog pads with host-driven/observed digital '
                     'GPIO on the existing PeekPoke bridge. Native multi-port PeekPoke support remains required. '
                     'No full native support or global inventory completeness is claimed.')
manifest.pop('eligibility_audit', None)
for t in manifest['targets']:
    if t['name'] == 'chipyard.GPIORocketConfig':
        t['configs'].insert(0, 'firechip.chip.WithFireSimGPIOBridge')
        t['adaptation'] += ' Analog GPIO pads become explicit host-resolved digital samples and observed output controls; input-enable gating remains hardware.'
manifest['planned_rows'] = 2 * len(manifest['platforms']) * __import__('math').prod(map(len, manifest['axes'].values()))
inventory = work / 'inventory.json'
assert not inventory.exists()
matrix.write_json(inventory, manifest)
compiler = ROOT / '.local/config-matrix/vitis-groundtest/compiler-307673b6e56d57d6c7f315fe6770919a49aa095851f906113f609a272565762c'
assert matrix.digest(compiler) == compiler.name.removeprefix('compiler-')
command = ['python3', str(ROOT / 'automation/config_matrix/matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', str(compiler), '--output',
           str(ROOT / '.local/config-matrix/gpio-peekpoke-before-native-20261120'),
           '--target', 'chipyard.GPIORocketConfig', '--platform', 'u250', '--baseline',
           '--jobs', '1', '--java-heap', '6G', '--elaboration-timeout', '900', '--compile-timeout', '7200']
matrix.write_json(work / 'target-launch.json', {'command': command,
                  'inventory_sha256': matrix.digest(inventory), 'compiler_sha256': matrix.digest(compiler)})
with (work / 'target.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
matrix.write_json(work / 'target-terminal.json', {'returncode': result.returncode})
print('GPIO development target terminal', result.returncode, flush=True)

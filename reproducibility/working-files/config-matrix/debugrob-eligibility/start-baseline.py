from pathlib import Path
import datetime
import json
import os
import shutil
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

work = ROOT / '.local/config-matrix/debugrob-eligibility'
parent = ROOT / '.local/config-matrix/hardware-eligibility-inventory-20261120/inventory.json'
manifest = json.loads(parent.read_text())
large = {'chipyard.Cloned64RocketConfig', 'chipyard.Cloned64MegaBoomV3Config',
         'chipyard.Cloned64MegaBoomV4Config', 'firechip.chip.Native64MegaBoomFAME5AuditConfig'}
priority = {'chipyard.RocketConfig': 0, 'chipyard.GENV256D128ShuttleConfig': 1,
            'chipyard.MINV128D64RocketConfig': 2}
manifest['targets'].sort(key=lambda t: (t['name'] in large, priority.get(t['name'], 3), t['name']))
manifest['scheduling'] = {'parent_inventory': str(parent), 'parent_sha256': matrix.digest(parent),
                          'large_targets_last': sorted(large), 'all_candidates_retained': True}
inventory = work / 'baseline-priority-inventory.json'
assert not inventory.exists()
matrix.write_json(inventory, manifest)
assert matrix.sources()[1] == manifest['sources']
assert matrix.digest(manifest['frontend']) == manifest['frontend_sha256']
compiler = ROOT / '.local/config-matrix/vitis-groundtest/compiler-307673b6e56d57d6c7f315fe6770919a49aa095851f906113f609a272565762c'
compiler_hash = matrix.digest(compiler)
assert compiler_hash == compiler.name.removeprefix('compiler-')
output = ROOT / '.local/config-matrix/latest-hardware-baseline-20261120'
assert not output.exists()
output.mkdir()
seeded = []
roots = ['vitis-current-baseline-20261120', 'current-source-baseline-20261120',
         'current-source-remaining-baseline-20261120', 'debugrob-eligibility']
for target in manifest['targets']:
    if target['eligibility'] == 'excluded':
        continue
    key = matrix.input_identity(manifest, target)
    for name in roots:
        source = ROOT / '.local/config-matrix' / name / 'inputs' / key
        receipt = source / 'result.json'
        if not receipt.exists():
            continue
        data = json.loads(receipt.read_text())
        if data['status'] != 'elaborated':
            continue
        assert data['target'] == target['name'] and data['configs'] == target['configs']
        assert data['input_schema'] == matrix.INPUT_SCHEMA
        assert all(matrix.digest(source / p) == h for p, h in data['products'].items())
        destination = output / 'inputs' / key
        destination.parent.mkdir(exist_ok=True)
        shutil.copytree(source, destination, copy_function=os.link)
        seeded.append({'target': target['name'], 'receipt': str(receipt),
                       'receipt_sha256': matrix.digest(receipt)})
        break
command = ['python3', str(ROOT / 'automation/config_matrix/matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', str(compiler), '--output', str(output),
           '--baseline', '--jobs', '1', '--java-heap', '6G',
           '--elaboration-timeout', '900', '--compile-timeout', '7200']
launch = {'command': command, 'compiler_sha256': compiler_hash,
          'frontend_sha256': manifest['frontend_sha256'], 'inventory_sha256': matrix.digest(inventory),
          'runner_sha256': matrix.digest(ROOT / 'automation/config_matrix/matrix.py'),
          'publication_sha256': matrix.digest(matrix.PUBLICATION), 'seeded_inputs': seeded,
          'planned_baseline_cells': sum(t['eligibility'] != 'excluded' for t in manifest['targets']) * len(manifest['platforms']),
          'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
matrix.write_json(work / 'baseline-launch.json', launch)
print('Starting latest native baseline:', launch['planned_baseline_cells'], 'cells;', len(seeded), 'verified input caches', flush=True)
with (work / 'baseline.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
assert matrix.digest(compiler) == compiler_hash
matrix.write_json(work / 'baseline-terminal.json', {'returncode': result.returncode,
                  'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()})
print('Latest baseline terminal:', result.returncode, flush=True)

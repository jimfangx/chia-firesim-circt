from pathlib import Path
from datetime import datetime, timezone
import json, shutil, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

inventory = root / '.local/config-matrix/constellation-inventory-v2-20261122/inventory.json'
manifest = json.loads(inventory.read_text())
compiler = json.loads((root / '.local/config-matrix/control-address-width-v3-20261122/compiler.json').read_text())
assert matrix.digest(compiler['path']) == compiler['sha256']
reference = root / '.local/config-matrix/constellation-frontend-v2-20261122'
fidelity = reference / 'target-module-comparison.json'
proof = json.loads(fidelity.read_text())
assert proof['status'] == 'passed' and len(proof['families']) == 3
elaborations = json.loads((reference / 'elaboration-results.json').read_text())
assert elaborations['all_invocations_finished']
selected = []
for step in elaborations['elaborations']:
    if not step['name'].endswith('-firesim'):
        continue
    assert step['frontend_sha256'] == manifest['frontend_sha256']
    target = next(t for t in manifest['targets'] if t['name'] == step['target'])
    selected.append(target['name'])
    source = reference / step['name']
    assert all(matrix.digest(source / n) == h for n, h in step['products'].items())
    destination = out / 'inputs' / matrix.input_identity(manifest, target)
    destination.parent.mkdir(exist_ok=True)
    shutil.copytree(source, destination)
    assert all(matrix.digest(destination / n) == h for n, h in step['products'].items())
    receipt = dict(step, status='elaborated', configs=target['configs'], input_schema=matrix.INPUT_SCHEMA,
                   paired_source_receipt=str(reference / 'elaboration-results.json'),
                   paired_source_receipt_sha256=matrix.digest(reference / 'elaboration-results.json'))
    matrix.write_json(destination / 'result.json', receipt)
command = ['python3', str(root / 'automation/config_matrix/constellation_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--baseline', '--jobs', '1', '--java-heap', '8G',
           '--elaboration-timeout', '604800', '--compile-timeout', '604800']
for target in selected:
    command.extend(['--target', target])
inputs = {str(p): matrix.digest(p) for p in [inventory, fidelity] + [root / 'automation/config_matrix' / n for n in
          ['constellation_matrix.py', 'control_matrix.py', 'library_matrix.py', 'matrix.py', 'extended_matrix.py']]}
record = {'command': command, 'compiler': compiler, 'frontend_sha256': manifest['frontend_sha256'],
          'input_sha256': inputs, 'planned_cells': 30,
          'scope': 'Original native NoC, TileLink, and AXI4 standalone tests with paired full target module fidelity checks, on all ten platforms. This selection does not establish all104 implemented target configurations or any evaluation/DPI eligibility.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}
matrix.write_json(out / 'launch.json', record)
with (out / 'run.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=run.returncode, completed_utc=datetime.now(timezone.utc).isoformat(),
              inputs_unchanged=all(matrix.digest(p) == h for p, h in inputs.items()))
matrix.write_json(out / 'terminal.json', record)
assert record['inputs_unchanged']
print('Constellation three-family platform baseline terminal', run.returncode, flush=True)
raise SystemExit(run.returncode)

from pathlib import Path
from datetime import datetime, timezone
import json, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

inventory = root / '.local/config-matrix/constellation-inventory-v2-20261122/inventory.json'
manifest = json.loads(inventory.read_text())
compiler = json.loads((root / '.local/config-matrix/control-address-width-v3-20261122/compiler.json').read_text())
assert matrix.digest(compiler['path']) == compiler['sha256']
fidelity = root / '.local/config-matrix/constellation-frontend-v2-20261122/target-module-comparison.json'
source_check = root / '.local/config-matrix/constellation-source-config-check-20261122/verification.json'
assert json.loads(fidelity.read_text())['status'] == 'passed'
current = json.loads(source_check.read_text())
assert current['inputs_unchanged'] and current['returncode'] == 0
assert current['compiled_classes'] == current['byte_identical_classes'] == 528
assert all(matrix.digest(p) == h for p, h in current['input_sha256'].items())
previous = {'constellation.test.TestConfig00', 'constellation.test.TLTestConfig00',
            'constellation.test.AXI4TestConfig00'}
selected = [t['name'] for t in manifest['targets'] if t['standalone_top_module'] and t['name'] not in previous]
assert len(selected) == 101
command = ['python3', str(root / 'automation/config_matrix/constellation_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--platform', 'f2', '--baseline', '--jobs', '1', '--java-heap', '8G',
           '--elaboration-timeout', '604800', '--compile-timeout', '604800']
for target in selected:
    command.extend(['--target', target])
inputs = {str(p): matrix.digest(p) for p in [inventory, fidelity, source_check] + [root / 'automation/config_matrix' / n for n in
          ['constellation_matrix.py', 'control_matrix.py', 'library_matrix.py', 'matrix.py', 'extended_matrix.py']]}
record = {'command': command, 'compiler': compiler, 'frontend_sha256': manifest['frontend_sha256'],
          'input_sha256': inputs, 'planned_cells': 101,
          'scope': 'Remaining101 original standalone NoC targets with mapped original harnesses, F2 baseline. Three other targets are independently compiling on all ten platforms. All528 Config classes freshly recompiled from current source and byte-identical to execution frontend. Other platforms/options, evaluation configs, parameterized fragments, and full Chipyard matrix remain pending.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}
matrix.write_json(out / 'launch.json', record)
with (out / 'run.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=run.returncode, completed_utc=datetime.now(timezone.utc).isoformat(),
              inputs_unchanged=all(matrix.digest(p) == h for p, h in inputs.items()))
matrix.write_json(out / 'terminal.json', record)
assert record['inputs_unchanged']
print('Constellation remaining101 targets F2 baseline terminal', run.returncode, flush=True)
raise SystemExit(run.returncode)

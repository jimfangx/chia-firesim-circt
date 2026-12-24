from pathlib import Path
import collections
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parentpath = base / 'tacit-current-platform-baselines-20261123/all20-verification.json'
parent = load(parentpath)
assert parent['status'] == 'passed_independent_all20_original_Tacit_baseline_cells_ten_platforms_native_SDK_resources_full_RTL_audit'
assert all(D(p) == sha for p, sha in parent['input_sha256'].items())
selectionpath = base / 'tacit-observer-inventory-20261123/observer-selection.json'
selection = load(selectionpath)
assert selection['status'] == 'passed_annotation_only_original_event_selection'
assert len(selection['targets']) == 2 and all(t['selected_original_event_count'] == 15 for t in selection['targets'])
assert all(D(p) == sha for p, sha in selection['input_sha256'].items())
compilerpath = base / 'ara-original-resource-native-support-20261123/compiler.json'
compiler = load(compilerpath)
assert D(compiler['path']) == compiler['sha256'] == parent['compiler_sha256']
inventory = base / 'tacit-observer-inventory-20261123/inventory.json'
command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--target', 'chipyard.TacitRocketConfig', '--target', 'chipyard.TacitShuttleConfig',
           '--platform', 'f2', '--platform', 'vitis', '--baseline', '--jobs', '1',
           '--axis', 'counter=', '--axis', 'counter=WithAutoCounter', '--axis', 'counter=WithAutoCounterPrintf',
           '--axis', 'asserts=', '--axis', 'asserts=WithSynthAsserts', '--compile-timeout', '604800']
pins = {str(p): D(p) for p in [Path(__file__), parentpath, selectionpath, compilerpath, inventory]}
record = dict(status='running', command=command, compiler=compiler, input_sha256=pins, planned_rows=24,
              scope='Original2Tacit targets xF2/Vitis x3countermodes x2assertionmodes, currente99compiler/exact99140frontend. Select15original reachable cover events per target, with only duplicate labels disambiguated; all original source hardware/event expressions/clocks/resets retained. Actual nonempty CSV/Printf activation, synthesized assertions, disabled full-product identity, SDK/resources/RTL and full360memory crossbar remain separate checks. No wholematrix/runtime/FPGA claim.',
              full_matrix_complete=False)
(out / 'launch.json').write_text(json.dumps(record, indent=2) + '\n')
with (out / 'native.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
rows = [load(p) for p in out.glob('rows/*/result.json')]
counts = dict(collections.Counter(r['status'] for r in rows))
record.update(status='native_terminal_pending_actual_activation_and_product_audits', framework_returncode=run.returncode,
              actual_rows=len(rows), row_counts=counts, all24_actual_rows_compiled=len(rows) == 24 and counts == {'compiled': 24})
assert all(D(p) == sha for p, sha in pins.items())
(out / 'launch.json').write_text(json.dumps(record, indent=2) + '\n')
print('Actual first24 Tacit option cells', counts, flush=True)
raise SystemExit(0 if run.returncode == 0 and record['all24_actual_rows_compiled'] else 1)

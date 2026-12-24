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
before = out / 'before-verification.json'
fidelity = out / 'fidelity-verification.json'
assert load(before)['status'] == 'reproduced_current_compiler_original_TacitShuttle_missing_trace_context_failure'
proof = load(fidelity)
assert proof['status'] == 'passed_all_three_original_targets_with_only_two_TacitShuttle_ASID_context_connects'
assert len(proof['cases']) == 3
assert sum(c['added_direct_ASID_context_connections'] for c in proof['cases']) == 2
compilerpath = base / 'ara-original-resource-native-support-20261123/compiler.json'
compiler = load(compilerpath)
inventory = base / 'tacit-shuttle-context-relative-20261123/fixed/inventory.json'
pins = {str(p): D(p) for p in [Path(__file__), before, fidelity, compilerpath, inventory]}
assert D(compiler['path']) == compiler['sha256']
command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out / 'fixed'),
           '--target', 'chipyard.TacitShuttleConfig', '--platform', 'f2', '--platform', 'vitis',
           '--baseline', '--jobs', '1', '--compile-timeout', '604800']
record = dict(status='running', command=command, compiler=compiler, input_sha256=pins, planned_rows=2,
              scope='Actual original TacitShuttle with only the missing CSR-ASID trace context connection repaired. Original parent failed on current compiler; all1518original hardware definitions and all annotations match after admitting only two direct context connects. F2/Vitis native recovery cells; SDK/resource/RTL/otherplatform/options and runtime remain separately required.',
              full_matrix_complete=False)
(out / 'native-launch.json').write_text(json.dumps(record, indent=2) + '\n')
with (out / 'native.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
rows = [load(p) for p in (out / 'fixed').glob('rows/*/result.json')]
counts = dict(collections.Counter(r['status'] for r in rows))
record.update(status='finished_pending_actual_row_SDK_resource_and_RTL_audit',
              framework_returncode=run.returncode, actual_rows=len(rows), row_counts=counts,
              both_actual_rows_compiled=len(rows) == 2 and counts == {'compiled': 2})
assert all(D(p) == sha for p, sha in pins.items())
(out / 'native-launch.json').write_text(json.dumps(record, indent=2) + '\n')
print('Actual TacitShuttle recovery rows', counts, flush=True)
raise SystemExit(0 if record['both_actual_rows_compiled'] and run.returncode == 0 else 1)

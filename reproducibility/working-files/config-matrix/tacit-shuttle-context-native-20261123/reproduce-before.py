from pathlib import Path
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
compilerpath = base / 'ara-original-resource-native-support-20261123/compiler.json'
compiler = load(compilerpath)
assert D(compiler['path']) == compiler['sha256']
inventory = base / 'ara-comments-preserved-20261123/inventory.json'
parents = [p for p in (out / 'parent').glob('inputs/*/result.json')
           if load(p)['target'] == 'chipyard.TacitShuttleConfig']
assert len(parents) == 1
input_receipt = parents[0]
source = load(input_receipt)
assert source['status'] == 'elaborated'
assert all(D(input_receipt.parent / name) == sha for name, sha in source['products'].items())
pins = {str(p): D(p) for p in [Path(__file__), compilerpath, inventory, input_receipt]}
command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out / 'parent'),
           '--target', 'chipyard.TacitShuttleConfig', '--platform', 'f2', '--baseline', '--jobs', '1',
           '--compile-timeout', '604800']
with (out / 'native-before.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
receipts = list((out / 'parent').glob('rows/*/result.json'))
assert len(receipts) == 1
row = load(receipts[0])
assert row['status'] == 'compile_failed' and row['returncode'] != 0
assert 'io_trace_core_ingress_ctx' in row['stderr_tail'] and 'not fully initialized' in row['stderr_tail']
assert all(D(p) == sha for p, sha in pins.items())
record = dict(status='reproduced_current_compiler_original_TacitShuttle_missing_trace_context_failure',
              input_sha256=pins, command=command, framework_returncode=run.returncode,
              native_receipt=str(receipts[0]), native_receipt_sha256=D(receipts[0]),
              compiler_sha256=compiler['sha256'], native_returncode=row['returncode'],
              native_diagnostic=row['stderr_tail'],
              scope='Fresh actual original current022bfrontend TacitShuttle F2 input rejected by currente99native compiler for exactly the missing trace context. No generic compiler failure substituted, initialization validation remains enabled. Source-repair fidelity and recovery remain pending.',
              full_matrix_complete=False)
(out / 'before-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], flush=True)

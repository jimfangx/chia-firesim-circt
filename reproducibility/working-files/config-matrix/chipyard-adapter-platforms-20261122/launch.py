from pathlib import Path
from datetime import datetime, timezone
import json, shutil, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

inventory = root / '.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
manifest = json.loads(inventory.read_text())
compiler = json.loads((root / '.local/config-matrix/control-address-width-v3-20261122/compiler.json').read_text())
assert matrix.digest(compiler['path']) == compiler['sha256']
reference = root / '.local/config-matrix/chipyard-adapter-fidelity-v3-20261122'
fidelity = reference / 'verification.json'
proof = json.loads(fidelity.read_text())
assert proof['status'] == 'passed' and len(proof['families']) == 4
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
    receipt = dict(step, status='elaborated', input_schema=matrix.INPUT_SCHEMA,
                   paired_source_receipt=str(reference / 'elaboration-results.json'),
                   paired_source_receipt_sha256=matrix.digest(reference / 'elaboration-results.json'))
    matrix.write_json(destination / 'result.json', receipt)
base_command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
                '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
                '--baseline', '--jobs', '1', '--java-heap', '8G',
                '--elaboration-timeout', '604800', '--compile-timeout', '604800']
for target in selected:
    base_command.extend(['--target', target])
sdk = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'),
       '--results', str(out), '--output', str(out / 'sdk'),
       '--probe', str(root / '.local/config-matrix/lbp32/header-probe.cc')]
inputs = {str(p): matrix.digest(p) for p in [inventory, fidelity] + [root / 'automation/config_matrix' / n for n in
          ['chipyard_matrix.py', 'control_matrix.py', 'matrix.py', 'extended_matrix.py', 'verify_sdk.py']]}
record = {'compiler': compiler, 'frontend_sha256': manifest['frontend_sha256'],
          'input_sha256': inputs, 'planned_unique_cells': 40, 'phases': [],
          'all_invocations_finished': False,
          'scope': 'Four original source-preserving Chipyard standalone targets on all ten platforms. F2/Vitis stage first, then full ten-platform selection reuses successful completed rows without native recompilation. All source-specific IO cells, serial tieoffs, UART clocks, and GPIO layout have paired fidelity proofs. Native failures, source capacity guards, and SDK failures remain distinct; no failure is silently dropped or counted as a pass.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}

def save():
    assert all(matrix.digest(p) == h for p, h in inputs.items())
    matrix.write_json(out / 'launch-results.json', record)

save()
for name, extra in [('f2-vitis', ['--platform', 'f2', '--platform', 'vitis']), ('all-platforms', [])]:
    command = base_command + extra
    print('Source-preserving adapter platform matrix starting', name, flush=True)
    with (out / ('run-' + name + '.log')).open('w') as log:
        native = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    summary = out / 'summary.json'
    if summary.exists():
        shutil.copy2(summary, out / ('summary-' + name + '.json'))
    with (out / ('sdk-' + name + '.log')).open('w') as log:
        runtime = subprocess.run(sdk, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    sdk_summary = out / 'sdk/verification.json'
    if sdk_summary.exists():
        shutil.copy2(sdk_summary, out / ('sdk-' + name + '.json'))
    record['phases'].append({'name': name, 'command': command, 'native_returncode': native.returncode,
                             'sdk_command': sdk, 'sdk_returncode': runtime.returncode})
    save()
    print('Source-preserving adapter platform matrix terminal', name, native.returncode, runtime.returncode, flush=True)
    if runtime.returncode:
        raise SystemExit(runtime.returncode)
record['all_invocations_finished'] = True
save()

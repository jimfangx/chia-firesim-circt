from pathlib import Path
import collections
import hashlib
import json
import shutil
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


auditpath = out / 'all24-verification.json'
audit = load(auditpath)
assert audit['status'] == 'passed_independent_all24_Tacit_counter_assertion_cells_native_SDK_resources_full_RTL_and_activation_audit'
assert audit['verified_cells'] == 24 and all(digest(p) == sha for p, sha in audit['input_sha256'].items())
inventory = base / 'tacit-observer-inventory-20261123/inventory.json'
manifest = load(inventory)
compiler = load(base / 'ara-original-resource-native-support-20261123/compiler.json')
assert digest(compiler['path']) == compiler['sha256'] == audit['compiler_sha256']
assert len(manifest['axes']['memory']) == 15
summary24 = out / 'summary-first24.json'
assert not summary24.exists()
shutil.copyfile(out / 'summary.json', summary24)
assert load(summary24)['counts'] == {'compiled': 24}
command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--target', 'chipyard.TacitRocketConfig', '--target', 'chipyard.TacitShuttleConfig',
           '--platform', 'f2', '--platform', 'vitis', '--baseline', '--jobs', '1',
           '--axis', 'counter=', '--axis', 'counter=WithAutoCounter', '--axis', 'counter=WithAutoCounterPrintf',
           '--axis', 'asserts=', '--axis', 'asserts=WithSynthAsserts', '--compile-timeout', '604800']
for memory in manifest['axes']['memory']:
    command += ['--axis', 'memory=' + memory]
pins = {str(p): digest(p) for p in [Path(__file__), auditpath, inventory, summary24]}
record = dict(status='running', command=command, compiler=compiler, input_sha256=pins,
              planned_unique_rows=360, already_independently_verified_rows=24,
              scope='Original2Tacit targets x15memory x3counter x2assertion xF2/Vitis=360unique cells. Same immutable inputs/compiler/frontend and output root retain the24completed native row identities and exact resource paths; runner revalidates/reuses those cells without duplicate counting. Preserve all24audit artifacts and SDK receipts; future360SDK checks must use a separate sdk360 directory. All360actual rows/activation/SDK/resources/full consumers and remainingaxes/platforms/runtime/FPGA/fullmatrix remain separate.',
              full_matrix_complete=False)
launchpath = out / 'memory360-launch.json'
assert not launchpath.exists()
launchpath.write_text(json.dumps(record, indent=2) + '\n')
with (out / 'memory360-native.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
rows = [load(p) for p in out.glob('rows/*/result.json')]
counts = dict(collections.Counter(r['status'] for r in rows))
record.update(status='native_terminal_pending_actual360_row_and_product_audits', framework_returncode=run.returncode,
              actual_rows=len(rows), row_counts=counts,
              all360_actual_rows_compiled=len(rows) == 360 and counts == {'compiled': 360})
assert all(digest(p) == sha for p, sha in pins.items())
launchpath.write_text(json.dumps(record, indent=2) + '\n')
print('Actual Tacit memory360 native cells', counts, flush=True)
raise SystemExit(0 if run.returncode == 0 and record['all360_actual_rows_compiled'] else 1)

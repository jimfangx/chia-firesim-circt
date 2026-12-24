from pathlib import Path
import collections
import hashlib
import json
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


auditpath = base / 'tacit-current-F2-Vitis-final-audit-20261123/verification.json'
audit = load(auditpath)
assert audit['status'] == 'passed_independent_original_TacitShuttle_F2_Vitis_source_repair_native_SDK_resources_full_RTL_audit'
assert all(digest(p) == sha for p, sha in audit['input_sha256'].items())
inventory = base / 'tacit-canonical-frontend-reproduction-20261123/inventory.json'
manifest = load(inventory)
assert digest(manifest['frontend']) == manifest['frontend_sha256'] == audit['frontend_sha256']
compilerpath = base / 'ara-original-resource-native-support-20261123/compiler.json'
compiler = load(compilerpath)
assert digest(compiler['path']) == compiler['sha256'] == audit['compiler_sha256']
all_platforms = ['f2', 'vitis', 'u200', 'u250', 'u280', 'vcu118', 'corigin', 'v80', 'f1', 'nitefury']
plans = [('rocket', 'chipyard.TacitRocketConfig', all_platforms),
         ('shuttle-other8', 'chipyard.TacitShuttleConfig', [p for p in all_platforms if p not in ['f2', 'vitis']])]
pins = {str(p): digest(p) for p in [Path(__file__), auditpath, inventory, compilerpath]}
record = dict(status='running', input_sha256=pins, compiler=compiler, planned_rows=18, runs=[],
              scope='All remaining baseline platforms for the two original Tacit targets: Rocket10 and Shuttle8. ShuttleF2/Vitis2already independently audited at same e99compiler/exact99140frontend; no duplicate counting. Fresh original target elaborations with canonical source frontend, full target recipes/architecture retained. Each actual row, SDK/resources/RTL and option/runtime/FPGA checks remain separate.',
              full_matrix_complete=False)


def save():
    assert all(digest(p) == sha for p, sha in pins.items())
    (out / 'launch.json').write_text(json.dumps(record, indent=2) + '\n')


save()
for name, target, platforms in plans:
    directory = out / name
    command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
               '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(directory),
               '--target', target, '--baseline', '--jobs', '1', '--compile-timeout', '604800',
               '--elaboration-timeout', '604800']
    for platform in platforms:
        command += ['--platform', platform]
    case = dict(name=name, target=target, platforms=platforms, command=command, status='running')
    record['runs'].append(case)
    save()
    with (out / (name + '.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    rows = [load(p) for p in directory.glob('rows/*/result.json')]
    counts = dict(collections.Counter(r['status'] for r in rows))
    case.update(status='native_terminal_pending_independent_product_audit', framework_returncode=run.returncode,
                actual_rows=len(rows), row_counts=counts,
                all_actual_rows_compiled=len(rows) == len(platforms) and counts == {'compiled': len(platforms)})
    save()
    print(target, 'actual rows', counts, flush=True)
    if run.returncode or len(rows) != len(platforms):
        raise SystemExit(1)
record.update(status='all_launchers_terminal_pending_actual_row_and_product_audits',
              all18_actual_rows_compiled=all(r['all_actual_rows_compiled'] for r in record['runs']))
save()

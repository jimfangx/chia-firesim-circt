from pathlib import Path
import collections
import datetime
import hashlib
import json
import subprocess
import time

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


inventory = base / 'tacit-canonical-frontend-reproduction-20261123/inventory.json'
manifest = load(inventory)
target = next(t for t in manifest['targets'] if t['name'] == 'chipyard.RadianceFP16ClusterConfig')
assert target['eligibility'] == 'candidate' and target['configs'][-1] == target['name']
compilerpath = base / 'ara-original-resource-native-support-20261123/compiler.json'
compiler = load(compilerpath)
assert digest(compiler['path']) == compiler['sha256']
assert digest(manifest['frontend']) == manifest['frontend_sha256']
source = root / 'generators/radiance/chipyard/RadianceConfigs.scala'
sourcebytes = source.read_text()
assert 'WithRadianceCores(8, location = InCluster(0), tensorCoreFP16 = true' in sourcebytes
assert 'WithRadianceGemmini(location = InCluster(0), dim = 16, accSizeInKB = 32' in sourcebytes
pins = {str(p): digest(p) for p in [Path(__file__), inventory, compilerpath, source, Path(manifest['frontend'])]}
record = dict(status='waiting_for_current_Radiance_platform_native_sweep', input_sha256=pins,
              compiler=compiler, frontend_sha256=manifest['frontend_sha256'], target=target,
              resource_gate_session=2199, started_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              scope='Original eight-core FP16 Radiance configuration,16x16 Gemmini and original128KiB shared memory. Full existing FireSim recipe from the unchanged237-record inventory, frozen e99 compiler and99140frontend. Queue after current Radiance platform native process completes. Elaboration/native status, complete hardware/source fidelity, SDK/resources/RTL consumers and remaining options/platforms remain separate. No substitution with four-core FP32 hardware or wholematrix/runtime/FPGA pass.',
              full_matrix_complete=False)
launchpath = out / 'launch-v2.json'
assert not launchpath.exists()


def save():
    assert all(digest(p) == h for p, h in pins.items())
    launchpath.write_text(json.dumps(record, indent=2) + '\n')


save()
parentpath = base / 'radiance-current-other9-platform-baselines-20261122/launch.json'
while True:
    try:
        parent = load(parentpath)
    except json.JSONDecodeError:
        time.sleep(5)
        continue
    if parent['status'] == 'finished_pending_independent_row_audit':
        compatibilitypath = base / 'radiance-nitefury-capacity-v2-20261123/verification.json'
        compatibility = load(compatibilitypath)
        assert compatibility['status'] == 'passed_original_source_Radiance_Nitefury_capacity_rejection_and_boundary_controls'
        assert compatibility['decision'] == 'source_platform_unsupported'
        assert all(digest(p) == h for p, h in compatibility['input_sha256'].items())
        assert parent['row_counts'] == {'compiled': 8, 'compile_failed': 1}
        pins[str(compatibilitypath)] = digest(compatibilitypath)
        record['source_capacity_rejection_reference'] = str(compatibilitypath)
        break
    time.sleep(5)
pins[str(parentpath)] = digest(parentpath)
command = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--target', target['name'], '--platform', 'f2', '--baseline', '--jobs', '1',
           '--elaboration-timeout', '604800', '--compile-timeout', '604800']
record.update(status='running_original_FP16_Radiance_F2', command=command)
save()
with (out / 'native.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
rows = [load(p) for p in out.glob('rows/*/result.json')]
counts = dict(collections.Counter(r['status'] for r in rows))
record.update(status='native_terminal_pending_original_source_hardware_and_product_audits',
              framework_returncode=run.returncode, row_counts=counts, actual_rows=len(rows),
              all_actual_rows_compiled=len(rows) == 1 and counts == {'compiled': 1},
              finished_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat())
save()
print('Actual original FP16 Radiance F2 statuses', counts, flush=True)
raise SystemExit(0 if record['all_actual_rows_compiled'] and run.returncode == 0 else 1)

import fcntl
import json
import os
from pathlib import Path
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

inventory = ROOT / '.local/config-matrix/feature-monitor-inventory-20261120/inventory.json'
manifest = json.loads(inventory.read_text())
assert matrix.digest(manifest['frontend']) == manifest['frontend_sha256']
assert matrix.sources()[1] == manifest['sources']
targets = ['chipyard.ShuttleCosimConfig', 'chipyard.Shuttle3WideCosimConfig',
           'chipyard.dmiShuttleCosimConfig', 'chipyard.MINV128D64RocketCosimConfig']
out = Path(__file__).resolve().parent
env = dict(os.environ)
env['RISCV'] = str(ROOT / '.conda-env/riscv-tools')
env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
records = []
for name in targets:
    target = next(t for t in manifest['targets'] if t['name'] == name)
    directory = out / 'inputs' / matrix.input_identity(manifest, target)
    receipt = directory / 'result.json'
    if receipt.exists():
        result = json.loads(receipt.read_text())
        assert result['status'] == 'elaborated'
        assert all(matrix.digest(directory / p) == h for p, h in result['products'].items())
    else:
        command = [manifest['java'], '-Xmx6G', '-cp', manifest['frontend'], 'chipyard.Generator',
                   '--target-dir', str(directory), '--name', 'FireSim', '--top-module',
                   'firechip.chip.FireSim', '--configs', ','.join(target['configs'])]
        with (ROOT / '.local/config-matrix/frontend.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            result = matrix.execute(command, directory, 900, env)
            extra, resources = ({}, [])
            if result['returncode'] == 0:
                extra, resources = matrix.snapshot_blackboxes(directory)
        products = {p: matrix.digest(directory / p) for p in ('FireSim.fir', 'FireSim.anno.json')
                    if (directory / p).is_file() and (directory / p).stat().st_size}
        good = result['returncode'] == 0 and len(products) == 2
        products.update(extra)
        result.update(target=name, configs=target['configs'], products=products,
                      input_schema=matrix.INPUT_SCHEMA, resources=resources,
                      status='elaborated' if good else 'elaboration_failed')
        matrix.write_json(receipt, result)
    print(name, result['status'], flush=True)
    records.append({'target': name, 'receipt': str(receipt), 'sha256': matrix.digest(receipt),
                    'status': result['status']})
    matrix.write_json(out / 'elaborations.json', {'inventory_sha256': matrix.digest(inventory),
                      'script_sha256': matrix.digest(__file__), 'records': records})

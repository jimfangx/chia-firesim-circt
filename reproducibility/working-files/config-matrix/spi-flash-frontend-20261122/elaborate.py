from pathlib import Path
from datetime import datetime, timezone
import fcntl, json, os, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
from hardware_fidelity import compare
parent = root / '.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
manifest = json.loads(parent.read_text())
frontend = out / 'frontend.jar'
layer = json.loads((out / 'frontend-build.json').read_text())
assert matrix.digest(frontend) == layer['frontend_sha256']
assert json.loads((out / 'build-result.json').read_text())['returncode'] == 0
names = ['chipyard.LargeSPIFlashROMRocketConfig', 'chipyard.SmallSPIFlashRocketConfig',
         'chipyard.ManyPeripheralsRocketConfig']
pins = {str(p): matrix.digest(p) for p in [parent, frontend, out / 'SPIFlashBridge.scala',
        out / 'build-result.json', out / 'frontend-build.json', Path(__file__),
        root / 'automation/config_matrix/hardware_fidelity.py']}
pins.update({str(root / p): h for p, h in manifest['sources'].items()})
record = {'input_sha256': pins, 'started_utc': datetime.now(timezone.utc).isoformat(),
          'elaborations': [], 'all_invocations_finished': False, 'full_matrix_complete': False,
          'scope': 'Aligned original TestHarness with original analog pads and flash RTL versus FireSim digital pad exchange. Exact original DigitalTop/controller definitions required; ChipTop pad wrapper is intentionally adapted. Native transforms, SDK metadata and runtime integration are separate pending checks.'}
def save():
    assert all(matrix.digest(p) == h for p, h in pins.items())
    matrix.write_json(out / 'elaboration-results.json', record)

env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
save()
for name in names:
    target = next(t for t in manifest['targets'] if t['name'] == name)
    adapter = 'configmatrix.WithWritableSPIFlashHostBridge' if 'SmallSPI' in name else 'configmatrix.WithReadOnlySPIFlashHostBridge'
    for mode, top, prepend in [('original', 'chipyard.harness.TestHarness', 'configmatrix.WithOriginalSPIFlashIOCells'),
                               ('firesim', 'firechip.chip.FireSim', adapter)]:
        directory = out / 'elaborations' / (name.rsplit('.', 1)[-1] + '-' + mode)
        directory.mkdir(parents=True, exist_ok=False)
        configs = [prepend] + target['configs']
        cmd = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(frontend),
               'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
               '--top-module', top, '--configs', ','.join(configs)]
        entry = {'target': name, 'mode': mode, 'configs': configs, 'command': cmd,
                 'output': str(directory), 'queued_utc': datetime.now(timezone.utc).isoformat()}
        matrix.write_json(directory / 'start.json', entry)
        with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            print('SPI target elaboration starting', name, mode, flush=True)
            start = time.monotonic()
            with (directory / 'stdout.log').open('w') as log:
                result = subprocess.run(cmd, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
            entry.update(returncode=result.returncode, seconds=round(time.monotonic() - start, 3))
            if result.returncode == 0:
                extra, resources = matrix.snapshot_blackboxes(directory)
                entry.update(resources=resources, products={n: matrix.digest(directory / n)
                             for n in ['FireSim.fir', 'FireSim.anno.json']})
                entry['products'].update(extra)
                entry['spi_metadata'] = {f.name: json.loads(f.read_text())
                                         for f in directory.glob('*.spiflash.json')}
        record['elaborations'].append(entry)
        save()
        print('SPI target elaboration terminal', name, mode, result.returncode, flush=True)
        if result.returncode:
            print((directory / 'stdout.log').read_text()[-6000:], flush=True)
            raise SystemExit(result.returncode)
    a, b = record['elaborations'][-2:]
    proof = compare(Path(a['output']) / 'FireSim.fir', Path(b['output']) / 'FireSim.fir', 'DigitalTop')
    matrix.write_json(out / (name.rsplit('.', 1)[-1] + '-digitaltop-comparison.json'), proof)
    print('Original DigitalTop fidelity', name, proof['status'], proof['identical_reachable_definitions'], flush=True)
    if proof['status'] != 'passed':
        print({k: proof[k] for k in ['changed_definitions', 'removed_definitions', 'added_definitions']}, flush=True)
        raise SystemExit(1)
record['all_invocations_finished'] = True
save()

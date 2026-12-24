from pathlib import Path
from datetime import datetime, timezone
import fcntl, json, os, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
from chipyard_matrix import verify_sources

inventory = root / '.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
manifest = json.loads(inventory.read_text())
frontend = Path(manifest['frontend'])
assert matrix.digest(frontend) == manifest['frontend_sha256']
verify_sources(manifest)
inputs = {str(p): matrix.digest(p) for p in [inventory, frontend,
          root / 'automation/config_matrix/chipyard_matrix.py']}
inputs.update({str(root / p): h for p, h in manifest['sources'].items()})
reference_frontend=root/'.local/config-matrix/custom-chiptop-key-repair-20261122/reference/frontend.jar'
inputs[str(reference_frontend)]=matrix.digest(reference_frontend)
source_change=root/'.local/config-matrix/custom-chiptop-key-repair-20261122/source-change.json'
inputs[str(source_change)]=matrix.digest(source_change)
record = {'input_sha256': inputs, 'elaborations': [], 'all_invocations_finished': False,
          'frontend_sha256': matrix.digest(frontend),
          'custom_lookup_reference': 'Original source fails on a stale unused Scala map key; custom reference disables only that unused lookup, compared against the repaired typed-key lookup. Both retain all original hardware source statements.',
          'scope': 'Four exact original standalone Chipyard configurations with source-specific bridge/IO-cell compositions. Original TestHarness versus FireSim, with identical required FireSim clock/gate/debug tweaks and trace visibility. Original custom IO factory, LLC serial tieoff, raw UART-TSI endpoint, and GPIO peripheral semantics retained; source hardware comparison required before native coverage credit.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}

def save():
    assert all(matrix.digest(p) == h for p, h in inputs.items())
    matrix.write_json(out / 'elaboration-results.json', record)

save()
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
for family, target_name in [('custom', 'chipyard.CustomIOChipTopRocketConfig'),
                            ('llc', 'chipyard.LLCChipletConfig'),
                            ('uarttsi', 'chipyard.UARTTSIRocketConfig'),
                            ('gpio', 'chipyard.GPIORocketConfig')]:
    target = next(t for t in manifest['targets'] if t['name'] == target_name)
    for mode, top in [('original', 'chipyard.harness.TestHarness'), ('firesim', 'firechip.chip.FireSim')]:
        name = family + '-' + mode
        directory = out / name
        directory.mkdir(exist_ok=False)
        selected_frontend = reference_frontend if family == 'custom' and mode == 'original' else frontend
        command = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(selected_frontend),
                   'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
                   '--top-module', top, '--configs', ','.join(target['configs'])]
        step = {'name': name, 'target': target['name'], 'configs': target['configs'], 'command': command,
                'frontend_sha256': matrix.digest(selected_frontend), 'top': top,
                'queued_utc': datetime.now(timezone.utc).isoformat()}
        matrix.write_json(directory / 'start.json', step)
        with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            print('Source-specific Chipyard elaboration starting', name, flush=True)
            start = time.monotonic()
            with (directory / 'stdout.log').open('w') as stdout, (directory / 'stderr.log').open('w') as stderr:
                run = subprocess.run(command, cwd=root, env=env, stdout=stdout, stderr=stderr)
            step.update(returncode=run.returncode, seconds=round(time.monotonic() - start, 3))
            if run.returncode == 0:
                extra, resources = matrix.snapshot_blackboxes(directory)
                step.update(resources=resources,
                            products={n: matrix.digest(directory / n) for n in ['FireSim.fir', 'FireSim.anno.json']})
                step['products'].update(extra)
        step['stderr_tail'] = (directory / 'stderr.log').read_text()[-6000:]
        record['elaborations'].append(step)
        save()
        print('Source-specific Chipyard elaboration terminal', name, run.returncode, flush=True)
        if run.returncode:
            print(step['stderr_tail'], flush=True)
            raise SystemExit(run.returncode)
record['all_invocations_finished'] = True
save()

from pathlib import Path
from datetime import datetime, timezone
import fcntl, json, os, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

inventory = root / '.local/config-matrix/constellation-inventory-v2-20261122/inventory.json'
manifest = json.loads(inventory.read_text())
frontend = Path(manifest['frontend'])
assert matrix.digest(frontend) == manifest['frontend_sha256']
targets = [t for t in manifest['targets'] if t['family'] == 'eval']
assert len(targets) == 9
paths = [inventory, frontend] + list((root / 'generators/constellation').rglob('*.scala'))
paths += [p for p in (root / 'generators/constellation/src/main/resources').rglob('*') if p.is_file()]
inputs = {str(p): matrix.digest(p) for p in paths}
record = {'input_sha256': inputs, 'elaborations': [], 'all_invocations_finished': False,
          'frontend_sha256': matrix.digest(frontend),
          'scope': 'Nine original standalone evaluation configurations on the original EvalHarness, without bridge/traffic replacement, to audit reachable simulator-backed traffic hardware. No eligibility decision or native compilation pass implied by elaboration alone.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}

def save():
    assert all(matrix.digest(p) == h for p, h in inputs.items())
    matrix.write_json(out / 'elaboration-results.json', record)

save()
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
for target in targets:
    directory = out / target['name'].rsplit('.', 1)[1]
    directory.mkdir(exist_ok=False)
    command = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(frontend),
               'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
               '--top-module', 'constellation.test.EvalHarness', '--configs', target['name']]
    step = {'target': target['name'], 'command': command, 'top': 'constellation.test.EvalHarness',
            'frontend_sha256': matrix.digest(frontend),
            'queued_utc': datetime.now(timezone.utc).isoformat()}
    matrix.write_json(directory / 'start.json', step)
    with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print('Original EvalHarness elaboration starting', target['name'], flush=True)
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
    print('Original EvalHarness elaboration terminal', target['name'], run.returncode, flush=True)
record['all_invocations_finished'] = True
save()

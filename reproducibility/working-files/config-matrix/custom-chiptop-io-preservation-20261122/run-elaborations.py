from pathlib import Path
from datetime import datetime, timezone
import fcntl, json, os, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

inventory = out / 'inventory.json'
manifest = json.loads(inventory.read_text())
frontend = Path(manifest['frontend'])
assert matrix.digest(frontend) == manifest['frontend_sha256']
assert matrix.sources()[1] == manifest['sources']
target = next(t for t in manifest['targets'] if t['name'] == 'chipyard.CustomIOChipTopRocketConfig')
assert target['configs'][0] == 'chipyard.example.WithCustomIOCells'
inputs = {str(p): matrix.digest(p) for p in [inventory, frontend,
          root / 'generators/chipyard/src/main/scala/example/CustomChipTop.scala',
          root / 'generators/chipyard/src/main/scala/config/RocketConfigs.scala']}
record = {'input_sha256': inputs, 'elaborations': [], 'all_invocations_finished': False,
          'frontend_sha256': matrix.digest(frontend),
          'scope': 'Original CustomIOChipTopRocketConfig, retaining its original CustomIOCellParams and original CustomChipTop implementation. Original TestHarness versus FireSim with identical required FireSim clock/gate/debug tweaks and trace visibility. No replacement of custom ChipTop, input/output cells, UART wiring, or target architecture.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}

def save():
    assert all(matrix.digest(p) == h for p, h in inputs.items())
    matrix.write_json(out / 'elaboration-results.json', record)

save()
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
for name, top in [('original-harness', 'chipyard.harness.TestHarness'), ('firesim-harness', 'firechip.chip.FireSim')]:
    directory = out / name
    directory.mkdir(exist_ok=False)
    command = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(frontend),
               'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
               '--top-module', top, '--configs', ','.join(target['configs'])]
    step = {'name': name, 'target': target['name'], 'configs': target['configs'], 'command': command,
            'frontend_sha256': matrix.digest(frontend), 'top': top,
            'queued_utc': datetime.now(timezone.utc).isoformat()}
    matrix.write_json(directory / 'start.json', step)
    with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print('Custom ChipTop source IO preservation elaboration starting', name, flush=True)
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
    print('Custom ChipTop source IO preservation elaboration terminal', name, run.returncode, flush=True)
    if run.returncode:
        print(step['stderr_tail'], flush=True)
        raise SystemExit(run.returncode)
record['all_invocations_finished'] = True
save()

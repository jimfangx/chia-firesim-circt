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
verify_sources(manifest)
frontend = Path(manifest['frontend'])
assert matrix.digest(frontend) == manifest['frontend_sha256']
target = next(t for t in manifest['targets'] if t['name'] == 'chipyard.GCDHLSRocketConfig')
mirror = json.loads((out / 'mirror.json').read_text())
working = Path(mirror['mirror'])
inputs = {str(p): matrix.digest(p) for p in [inventory, frontend, out / 'mirror.json',
          out / 'source-inputs.json', out / 'bin/vitis_hls']}
inputs.update(mirror['input_sha256'])
inputs.update(mirror['generated_sha256'])
record = {'input_sha256': inputs, 'elaborations': [], 'all_invocations_finished': False,
          'frontend_sha256': manifest['frontend_sha256'], 'target': target['name'],
          'scope': 'Original GCDHLSRocketConfig and original HLSGCDAccelBlackBox constructor, unchanged C++/Tcl/Makefile and exact Vitis2025.2 generated RTL. Original TestHarness versus FireSim using identical required FireSim tweaks. Working directory alone is isolated for original make outputs; no source HDL/model substituted.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}

def save():
    assert all(matrix.digest(p) == h for p, h in inputs.items())
    matrix.write_json(out / 'elaboration-results.json', record)

save()
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(out / 'bin') + ':' + str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
for name, top in [('original-harness', 'chipyard.harness.TestHarness'), ('firesim-harness', 'firechip.chip.FireSim')]:
    directory = out / name
    directory.mkdir(exist_ok=False)
    command = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(frontend),
               'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
               '--top-module', top, '--configs', ','.join(target['configs'])]
    step = {'name': name, 'target': target['name'], 'configs': target['configs'], 'command': command,
            'frontend_sha256': manifest['frontend_sha256'], 'top': top, 'working_directory': str(working),
            'queued_utc': datetime.now(timezone.utc).isoformat()}
    matrix.write_json(directory / 'start.json', step)
    with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print('Original HLS target elaboration starting', name, flush=True)
        start = time.monotonic()
        with (directory / 'stdout.log').open('w') as stdout, (directory / 'stderr.log').open('w') as stderr:
            run = subprocess.run(command, cwd=working, env=env, stdout=stdout, stderr=stderr)
        step.update(returncode=run.returncode, seconds=round(time.monotonic() - start, 3))
        if run.returncode == 0:
            extra, resources = matrix.snapshot_blackboxes(directory)
            step.update(resources=resources,
                        products={n: matrix.digest(directory / n) for n in ['FireSim.fir', 'FireSim.anno.json']})
            step['products'].update(extra)
    step['stderr_tail'] = (directory / 'stderr.log').read_text()[-6000:]
    record['elaborations'].append(step)
    save()
    print('Original HLS target elaboration terminal', name, run.returncode, flush=True)
    if run.returncode:
        print(step['stderr_tail'], flush=True)
        raise SystemExit(run.returncode)
record['all_invocations_finished'] = True
save()

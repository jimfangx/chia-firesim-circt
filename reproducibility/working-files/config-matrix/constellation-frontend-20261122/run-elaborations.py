from pathlib import Path
from datetime import datetime, timezone
import fcntl, json, os, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

build = json.loads((out / 'build-result.json').read_text())
overlay = json.loads((out / 'frontend-build.json').read_text())
assert build['returncode'] == 0 and build['inputs_unchanged']
assert all(matrix.digest(p) == h for p, h in build['input_sha256'].items())
frontend = Path(overlay['frontend'])
assert matrix.digest(frontend) == overlay['frontend_sha256']
inputs = dict(build['input_sha256'], **{str(frontend): matrix.digest(frontend)})
record = {'input_sha256': inputs, 'elaborations': [], 'all_invocations_finished': False,
          'frontend_sha256': matrix.digest(frontend),
          'scope': 'Three original Constellation standalone harnesses, with original configs and traffic generators, paired against wrappers adding clock/reset/peek-poke and original success signal GroundTest bridges. No topology, traffic, check, or success reduction changes.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}

def save():
    assert all(matrix.digest(p) == h for p, h in inputs.items())
    matrix.write_json(out / 'elaboration-results.json', record)

save()
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
for family, target, original, adapted in [
    ('native', 'constellation.test.TestConfig00', 'constellation.test.TestHarness', 'configmatrix.NativeNoCFireSimHarness'),
    ('tl', 'constellation.test.TLTestConfig00', 'constellation.test.TLTestHarness', 'configmatrix.TLNoCFireSimHarness'),
    ('axi4', 'constellation.test.AXI4TestConfig00', 'constellation.test.AXI4TestHarness', 'configmatrix.AXI4NoCFireSimHarness')]:
    for mode, top in [('original', original), ('firesim', adapted)]:
        name = family + '-' + mode
        directory = out / name
        directory.mkdir(exist_ok=False)
        command = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(frontend),
                   'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
                   '--top-module', top, '--configs', target]
        step = {'name': name, 'target': target, 'command': command, 'top': top,
                'frontend_sha256': matrix.digest(frontend),
                'queued_utc': datetime.now(timezone.utc).isoformat()}
        matrix.write_json(directory / 'start.json', step)
        with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            print('Constellation elaboration starting', name, flush=True)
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
        print('Constellation elaboration terminal', name, run.returncode, flush=True)
        if run.returncode:
            print(step['stderr_tail'], flush=True)
            raise SystemExit(run.returncode)
record['all_invocations_finished'] = True
save()

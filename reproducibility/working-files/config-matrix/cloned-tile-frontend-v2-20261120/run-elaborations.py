from pathlib import Path
from datetime import datetime, timezone
import fcntl, hashlib, json, os, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
build = out.parent / 'cloned-tile-frontend-20261120/build-v2'
compile_record = json.loads((build / 'compile-result.json').read_text())
assert len(compile_record['steps']) == 2 and all(s['returncode'] == 0 for s in compile_record['steps'])
assert compile_record['inputs_unchanged']
assert all(digest(p) == h for p, h in compile_record['input_sha256'].items())
base = root / '.local/config-matrix/gpio-peekpoke-frontend/frontend.jar'
reference = build / 'reference.jar'
repaired = build / 'frontend.jar'
java = root / '.conda-env/lib/jvm/bin/java'
inputs = {str(p): digest(p) for p in [base, reference, repaired,
    build / 'FireSim.scala', root / 'automation/config_matrix/reference/FireSimClonePrototypes.scala',
    root / 'generators/chipyard/src/main/scala/config/BoomConfigs.scala']}
record = {'input_sha256': inputs, 'elaborations': [], 'all_invocations_finished': False,
          'scope': 'Exact original 64-clone BOOM target and un-cloned SmallBoomV3 control. Reference disables only two annotation producers; repair redirects them to existing diplomatic prototype modules. No target attachment or architectural configuration changes. Both paired clone variants also fix SortedSet.zip trace ordering to retain hart-index order.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}
def save():
    record['inputs_unchanged'] = all(digest(p) == h for p, h in inputs.items())
    assert record['inputs_unchanged']
    matrix.write_json(out / 'elaboration-results.json', record)
save()
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
for name, target, frontend, extra in [
        ('clone-reference', 'chipyard.Cloned64MegaBoomV3Config', reference,
         ['configmatrix.WithoutFireSimTileAnnotations']),
        ('clone-repaired', 'chipyard.Cloned64MegaBoomV3Config', repaired, []),
        ('small-original', 'chipyard.SmallBoomV3Config', base, []),
        ('small-repaired', 'chipyard.SmallBoomV3Config', repaired, [])]:
    directory = out / name
    directory.mkdir(exist_ok=False)
    configs = extra + ['firechip.chip.WithFireSimMultiChipAdapters',
        'firechip.chip.WithDefaultFireSimBridges', 'firechip.chip.WithMinimalFireSimDesignTweaks',
        'chipyard.config.WithTraceIO', target]
    command = [str(java), '-Xmx8G', '-cp', str(frontend), 'chipyard.Generator',
        '--target-dir', str(directory), '--name', 'FireSim', '--top-module',
        'firechip.chip.FireSim', '--configs', ','.join(configs)]
    step = {'name': name, 'target': target, 'command': command,
            'frontend_sha256': digest(frontend), 'queued_utc': datetime.now(timezone.utc).isoformat()}
    matrix.write_json(directory / 'start.json', step)
    with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print('Clone fidelity elaboration starting', name, flush=True)
        start = time.monotonic()
        with (directory / 'stdout.log').open('w') as stdout, (directory / 'stderr.log').open('w') as stderr:
            run = subprocess.run(command, cwd=root, env=env, stdout=stdout, stderr=stderr)
        step.update(returncode=run.returncode, seconds=round(time.monotonic() - start, 3))
        if run.returncode == 0:
            extra_products, resources = matrix.snapshot_blackboxes(directory)
            step['resources'] = resources
            step['products'] = {n: digest(directory / n) for n in ['FireSim.fir', 'FireSim.anno.json']}
            step['products'].update(extra_products)
    step['stderr_tail'] = (directory / 'stderr.log').read_text()[-6000:]
    record['elaborations'].append(step)
    save()
    print('Clone fidelity elaboration terminal', name, run.returncode, flush=True)
    if run.returncode:
        print(step['stderr_tail'], flush=True)
        raise SystemExit(run.returncode)
record['all_invocations_finished'] = True
save()

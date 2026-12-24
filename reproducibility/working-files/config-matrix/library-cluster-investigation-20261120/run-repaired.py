from pathlib import Path
import collections, fcntl, hashlib, json, os, shlex, subprocess, sys, time
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
manifest = json.loads((root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json').read_text())
fidelity = json.loads((out / 'parameters-verification.json').read_text())
frontend = out / 'frontend.jar'
assert fidelity['status'] == 'passed' and digest(frontend) == fidelity['frontend_sha256']
compiler = json.loads((root / '.local/config-matrix/dmi-bridge/integration/compiler.json').read_text())
assert digest(compiler['path']) == compiler['sha256']
source_inputs = {str(root / p): h for p, h in manifest['library_source_inputs'].items()}
source_inputs[str(root / 'automation/config_matrix/reference/LibraryClusterLocations.scala')] = digest(root / 'automation/config_matrix/reference/LibraryClusterLocations.scala')
source_inputs[str(frontend)] = fidelity['frontend_sha256']
assert all(digest(p) == h for p, h in source_inputs.items())
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
record = {'compiler': compiler, 'frontend_sha256': fidelity['frontend_sha256'],
          'source_sha256': source_inputs, 'started_utc': datetime.now(timezone.utc).isoformat(),
          'parameter_verification': str(out / 'parameters-verification.json'),
          'scope': 'Repair only the four nested-cluster default bus references; original seven-core hierarchy retained. Original TestHarness and FireSim harness elaborated independently.',
          'elaborations': [], 'compilations': [], 'all_invocations_finished': False,
          'full_matrix_complete': False}
def save():
    record['sources_unchanged'] = all(digest(p) == h for p, h in source_inputs.items())
    assert record['sources_unchanged']
    matrix.write_json(out / 'repaired-results.json', record)
save()
for name, top, fragments in [
        ('repaired-original-harness', 'freechips.rocketchip.system.TestHarness', []),
        ('repaired-firesim-harness', 'configmatrix.LibraryRocketHarness', ['configmatrix.WithLibraryFireSimClocking'])]:
    directory = out / name
    directory.mkdir(exist_ok=False)
    configs = fragments + ['configmatrix.WithLibraryNestedClusterLocations', 'freechips.rocketchip.system.ClusterConfig']
    command = [manifest['java'], '-Xmx8G', '-cp', str(frontend), 'chipyard.Generator',
               '--target-dir', str(directory), '--name', 'FireSim', '--top-module', top,
               '--configs', ','.join(configs)]
    step = {'name': name, 'command': command, 'working_directory': str(root / 'generators/rocket-chip')}
    with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print('Repaired ClusterConfig elaboration starting', name, flush=True)
        start = time.monotonic()
        with (directory / 'stdout.log').open('w') as stdout, (directory / 'stderr.log').open('w') as stderr:
            run = subprocess.run(command, cwd=step['working_directory'], env=env, stdout=stdout, stderr=stderr)
        step.update(returncode=run.returncode, seconds=round(time.monotonic() - start, 3))
        if run.returncode == 0:
            extra, resources = matrix.snapshot_blackboxes(directory)
            step['resources'] = resources
            step['products'] = {n: digest(directory / n) for n in ['FireSim.fir', 'FireSim.anno.json']}
            step['products'].update(extra)
    if run.returncode:
        step['stderr_tail'] = (directory / 'stderr.log').read_text()[-7000:]
    record['elaborations'].append(step)
    save()
    print('Repaired ClusterConfig elaboration terminal', name, run.returncode, flush=True)
    if run.returncode:
        print(step['stderr_tail'], flush=True)
        record['all_invocations_finished'] = True
        save()
        raise SystemExit(1)

source = out / 'repaired-firesim-harness'
constructors = lambda xs: collections.Counter(json.dumps((x['widgetClass'], x.get('widgetConstructorKey')), sort_keys=True) for x in xs if 'widgetClass' in x)
for platform in ['f2', 'vitis']:
    directory = out / ('native-' + platform)
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file',
               str(source / 'FireSim.anno.json'), '--output-dir', str(directory),
               '--compile-baseline', '--platform-config', manifest['platforms'][platform],
               '--nic-mode=normal', '--output-filename-base', 'FireSim-generated']
    start = time.monotonic()
    with (out / ('native-' + platform + '.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    products, error = matrix.complete_files(directory, platform) if run.returncode == 0 else ({}, 'native compile failed')
    step = {'platform': platform, 'command': command, 'returncode': run.returncode,
            'seconds': round(time.monotonic() - start, 3), 'products': products,
            'error': error, 'status': 'compiled' if run.returncode == 0 and not error else 'compile_failed'}
    if step['status'] == 'compiled':
        assert not (constructors(json.loads((source / 'FireSim.anno.json').read_text())) - constructors(json.loads((directory / 'post-bridge-extraction-all.json').read_text())))
        step['original_bridge_constructors_retained'] = True
        cpp = out / ('sdk-' + platform + '.cpp')
        cpp.write_bytes((root / '.local/config-matrix/lbp32/header-probe.cc').read_bytes())
        dep = cpp.with_suffix('.d')
        sdk = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep),
               '-MT', 'runtime-check', '-I' + str(directory),
               '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
               '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'),
               '-I' + str(root / '.conda-env/include'), str(cpp)]
        check = subprocess.run(sdk, capture_output=True, text=True)
        cpp.with_suffix('.log').write_text(check.stdout + check.stderr)
        step.update(sdk_command=sdk, sdk_returncode=check.returncode)
        if check.returncode:
            step['status'] = 'sdk_failed'
        else:
            deps = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
            step['sdk_input_sha256'] = {str(Path(p).resolve()): digest(p) for p in deps}
    else:
        step['log_tail'] = (out / ('native-' + platform + '.log')).read_text()[-7000:]
    record['compilations'].append(step)
    save()
    print('Repaired ClusterConfig', platform, step['status'], flush=True)
record['all_invocations_finished'] = True
save()

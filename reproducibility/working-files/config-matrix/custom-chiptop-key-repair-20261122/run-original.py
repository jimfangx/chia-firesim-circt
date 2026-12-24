from pathlib import Path
import fcntl, hashlib, json, os, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
frontend = root / '.local/config-matrix/raw-uart-tsi-frontend-20261122/frontend.jar'
directory = out / 'original-source-harness'
directory.mkdir(exist_ok=False)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
inputs = {str(p): sha(p) for p in [frontend, root / 'generators/chipyard/src/main/scala/example/CustomChipTop.scala']}
command = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx8G', '-cp', str(frontend), 'chipyard.Generator',
           '--target-dir', str(directory), '--name', 'FireSim', '--top-module', 'chipyard.harness.TestHarness',
           '--configs', 'chipyard.CustomIOChipTopRocketConfig']
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    print('Unmodified source custom ChipTop original harness starting', flush=True)
    with (directory / 'stdout.log').open('w') as stdout, (directory / 'stderr.log').open('w') as stderr:
        run = subprocess.run(command, cwd=root, env=env, stdout=stdout, stderr=stderr)
text = (directory / 'stderr.log').read_text()
expected = 'key not found: interface testchipip.CanHavePeripheryTLSerial'
result = {'command': command, 'returncode': run.returncode, 'original_source_lookup_defect_reproduced': run.returncode != 0 and expected in text,
          'input_sha256': inputs, 'inputs_unchanged': all(sha(p) == h for p, h in inputs.items()),
          'scope': 'Original target and original TestHarness without FireSim bridge/default cell/tweak compositions. Failure is an original Scala map key defect, not evidence of FPGA ineligibility.'}
(out / 'original-source-result.json').write_text(json.dumps(result, indent=2) + '\n')
assert result['inputs_unchanged'] and result['original_source_lookup_defect_reproduced'], text[-6000:]
print('Original standalone source lookup defect reproduced', flush=True)

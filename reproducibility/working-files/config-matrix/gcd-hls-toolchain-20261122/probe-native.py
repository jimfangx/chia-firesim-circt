from pathlib import Path
import hashlib, json, subprocess, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
compiler = json.loads((root / '.local/config-matrix/control-address-width-v3-20261122/compiler.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(compiler['path']) == compiler['sha256']
source = out / 'firesim-harness'
destination = out / 'native-f2-initial'
assert not destination.exists()
inputs = {str(source / n): digest(source / n) for n in ['FireSim.fir', 'FireSim.anno.json']}
command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
           '--output-dir', str(destination), '--compile-baseline', '--platform-config', 'BaseF2Config',
           '--nic-mode=normal', '--output-filename-base', 'FireSim-generated']
start = time.monotonic()
with (out / 'native-f2-initial.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
result = {'compiler': compiler, 'command': command, 'returncode': run.returncode,
          'seconds': round(time.monotonic() - start, 3), 'input_sha256': inputs,
          'inputs_unchanged': all(digest(p) == h for p, h in inputs.items()),
          'log_tail': (out / 'native-f2-initial.log').read_text()[-6000:],
          'scope': 'Initial actual original HLS target/native compiler compatibility probe. Exact original source-generated RTL and original bridge constructors retained. Failure remains a compiler coverage gap, not source ineligibility.',
          'full_matrix_complete': False}
(out / 'native-f2-initial.json').write_text(json.dumps(result, indent=2) + '\n')
assert result['inputs_unchanged']
print('Original HLS native F2 probe terminal', run.returncode, flush=True)

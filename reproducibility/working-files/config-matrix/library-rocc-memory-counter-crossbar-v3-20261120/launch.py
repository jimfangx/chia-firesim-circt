from pathlib import Path
import hashlib, json, shutil, subprocess
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
inventory = root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json'
manifest = json.loads(inventory.read_text())
compiler = json.loads((root / '.local/config-matrix/latency-pipe-llc-integration-v2/compiler.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(compiler['path']) == compiler['sha256']
assert digest(manifest['frontend']) == manifest['frontend_sha256']
source = root / '.local/config-matrix/library-rocket-feature-probes-20261120/inputs/d6cab891897185a79b48b24c89d8917d109200256ba9fc46a5387fa50992e5c9'
receipt = json.loads((source / 'result.json').read_text())
assert receipt['target'] == 'freechips.rocketchip.system.RoccExampleConfig' and receipt['status'] == 'elaborated'
assert all(digest(source / p) == h for p, h in receipt['products'].items())
destination = out / 'inputs' / source.name
destination.parent.mkdir(exist_ok=True)
shutil.copytree(source, destination)
assert all(digest(destination / p) == h for p, h in receipt['products'].items())
command = ['python3', str(root / 'automation/config_matrix/library_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--target', receipt['target'], '--platform', 'f2', '--platform', 'vitis',
           '--baseline', '--jobs', '1', '--java-heap', '8G',
           '--elaboration-timeout', '7200', '--compile-timeout', '7200']
for memory in manifest['axes']['memory']:
    if memory and memory != 'LBP32R32WLLC4MB':
        command += ['--axis', 'memory=' + memory]
for counter in manifest['axes']['counter']:
    command += ['--axis', 'counter=' + counter]
for assertion in manifest['axes']['asserts']:
    command += ['--axis', 'asserts=' + assertion]
inputs = {str(p): digest(p) for p in [inventory, root / 'automation/config_matrix/library_matrix.py',
          root / 'automation/config_matrix/matrix.py', root / 'automation/config_matrix/extended_matrix.py']}
record = {'command': command, 'compiler': compiler, 'frontend_sha256': manifest['frontend_sha256'],
          'source_receipt': str(source / 'result.json'), 'source_receipt_sha256': digest(source / 'result.json'),
          'source_products_verified_identical': True, 'input_sha256': inputs, 'planned_cells': 156,
          'scope': 'Original four-accelerator RoCC example: thirteen nonbaseline memory profiles (LP+LLC already verified independently on this compiler) x three counter modes x two assertion modes x F2/Vitis. Exact existing frontend products; no new generation. Counter-mode acceptance does not itself prove counter hardware was emitted.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}
(out / 'launch.json').write_text(json.dumps(record, indent=2) + '\n')
with (out / 'run.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=run.returncode, completed_utc=datetime.now(timezone.utc).isoformat(),
              inputs_unchanged=all(digest(p) == h for p, h in inputs.items()))
(out / 'terminal.json').write_text(json.dumps(record, indent=2) + '\n')
assert record['inputs_unchanged']
print('RoCC memory/counter/assertion crossbar terminal', run.returncode, flush=True)
raise SystemExit(run.returncode)

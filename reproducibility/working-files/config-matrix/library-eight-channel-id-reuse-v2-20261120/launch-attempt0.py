from pathlib import Path
import hashlib, json, shutil, subprocess
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
inventory = root / '.local/config-matrix/library-rocket-inventory-v2-extended-20261120/inventory.json'
manifest = json.loads(inventory.read_text())
compiler = json.loads((root / '.local/config-matrix/latency-pipe-llc-integration-v2/compiler.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(compiler['path']) == compiler['sha256']
assert digest(manifest['frontend']) == manifest['frontend_sha256']
source = root / '.local/config-matrix/library-rocket-expanded-baseline-20261120/inputs/16b96055a75109efd3224276b2879db95bf70669f11f2fe34003225038212dc2'
receipt = json.loads((source / 'result.json').read_text())
assert receipt['target'] == 'freechips.rocketchip.system.EightChannelConfig' and receipt['status'] == 'elaborated'
assert all(digest(source / p) == h for p, h in receipt['products'].items())
destination = out / 'inputs' / source.name
destination.parent.mkdir(exist_ok=True)
shutil.copytree(source, destination)
assert all(digest(destination / p) == h for p, h in receipt['products'].items())
command = ['python3', str(root / 'automation/config_matrix/library_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--target', receipt['target'], '--platform', 'vcu118',
           '--baseline', '--jobs', '1', '--java-heap', '8G',
           '--elaboration-timeout', '7200', '--compile-timeout', '7200']
command += ['--axis', 'host_id_reuse=idbits=2,flight=7']
inputs = {str(p): digest(p) for p in [inventory, root / 'automation/config_matrix/library_matrix.py',
          root / 'automation/config_matrix/matrix.py', root / 'automation/config_matrix/extended_matrix.py']}
record = {'command': command, 'compiler': compiler, 'frontend_sha256': manifest['frontend_sha256'],
          'source_receipt': str(source / 'result.json'), 'source_receipt_sha256': digest(source / 'result.json'),
          'source_products_verified_identical': True, 'input_sha256': inputs, 'planned_cells': 1,
          'scope': 'Original EightChannelConfig and all its FASED regions; VCU118 with explicit source-supported host ID reuse (2 bits, 7 in flight). Original default-profile physical-ID rejection remains historical evidence. Exact source products, no target ID or architecture reduction.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}
(out / 'launch.json').write_text(json.dumps(record, indent=2) + '\n')
with (out / 'run.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=run.returncode, completed_utc=datetime.now(timezone.utc).isoformat(),
              inputs_unchanged=all(digest(p) == h for p, h in inputs.items()))
(out / 'terminal.json').write_text(json.dumps(record, indent=2) + '\n')
assert record['inputs_unchanged']
print('EightChannel VCU118 explicit reuse terminal', run.returncode, flush=True)
raise SystemExit(run.returncode)

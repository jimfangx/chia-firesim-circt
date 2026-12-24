from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, shutil, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
inventory = root / '.local/config-matrix/library-control-width-inventory-20261122/inventory.json'
manifest = json.loads(inventory.read_text())
compiler = json.loads((root / '.local/config-matrix/control-address-width-v3-20261122/compiler.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(compiler['path']) == compiler['sha256']
assert digest(manifest['frontend']) == manifest['frontend_sha256']
names = ['EightChannelConfig', 'OctoChannelBenchmarkConfig', 'QuadChannelBenchmarkConfig']
sources = root / '.local/config-matrix/library-rocket-expanded-baseline-20261120/inputs'
receipts = []
for name in names:
    target = 'freechips.rocketchip.system.' + name
    matches = [(p, json.loads(p.read_text())) for p in sources.glob('*/result.json')]
    matches = [(p, j) for p, j in matches if j.get('target') == target and j['status'] == 'elaborated']
    assert len(matches) == 1
    p, j = matches[0]
    assert all(digest(p.parent / n) == h for n, h in j['products'].items())
    destination = out / 'inputs' / p.parent.name
    destination.parent.mkdir(exist_ok=True)
    shutil.copytree(p.parent, destination)
    assert all(digest(destination / n) == h for n, h in j['products'].items())
    receipts.append({'path': str(p), 'sha256': digest(p), 'target': target})
command = ['python3', str(root / 'automation/config_matrix/control_matrix.py'), 'run',
           '--inventory', str(inventory), '--compiler', compiler['path'], '--output', str(out),
           '--platform', 'vcu118', '--baseline', '--jobs', '1', '--java-heap', '8G',
           '--elaboration-timeout', '604800', '--compile-timeout', '604800',
           '--axis', 'host_id_reuse=idbits=2,flight=7',
           '--axis', 'control_address_bits=',
           '--axis', 'control_address_bits=ctrlbits=13',
           '--axis', 'control_address_bits=ctrlbits=16']
for name in names:
    command.extend(['--target', 'freechips.rocketchip.system.' + name])
inputs = {str(p): digest(p) for p in [inventory] + [root / 'automation/config_matrix' / n for n in
          ['control_matrix.py', 'library_matrix.py', 'matrix.py', 'extended_matrix.py']]}
record = {'command': command, 'compiler': compiler, 'frontend_sha256': manifest['frontend_sha256'],
          'source_receipts': receipts, 'input_sha256': inputs, 'planned_cells': 9,
          'scope': 'Original three multichannel library targets on VCU118, source-supported host ID reuse (2 bits, 7 credits), and default/13/16 control address bits. Exact cached targets and bridge constructors retained; source default ID-span rejections remain historical evidence.',
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False}
(out / 'launch.json').write_text(json.dumps(record, indent=2) + '\n')
with (out / 'run.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=run.returncode, completed_utc=datetime.now(timezone.utc).isoformat(),
              inputs_unchanged=all(digest(p) == h for p, h in inputs.items()))
(out / 'terminal.json').write_text(json.dumps(record, indent=2) + '\n')
assert record['inputs_unchanged']
print('Control width and ID reuse matrix terminal', run.returncode, flush=True)
raise SystemExit(run.returncode)

from pathlib import Path
import json, os, shutil, subprocess, sys, time
root = Path.cwd()
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
inventory = root / '.local/config-matrix/catalog-f2-upstream64/inventory.json'
manifest = json.loads(inventory.read_text())
target = next(t for t in manifest['targets'] if t['name'] == 'chipyard.RocketConfig')
key = matrix.input_identity(manifest, target)
source = root / '.local/config-matrix/f2-upstream64-native/inputs' / key
receipt = source / 'result.json'
deadline = time.monotonic() + 3600
while not receipt.exists() and time.monotonic() < deadline:
    time.sleep(2)
metadata = json.loads(receipt.read_text())
assert metadata['status'] == 'elaborated'
for name, expected in metadata['products'].items(): assert matrix.digest(source / name) == expected
output = root / '.local/config-matrix/f2-upstream64-regressions'
destination = output / 'inputs' / key
destination.parent.mkdir(parents=True, exist_ok=True)
if not destination.exists(): shutil.copytree(source, destination, copy_function=os.link)
command = [sys.executable, str(root / 'automation/config_matrix/matrix.py'), 'run', '--inventory', str(inventory),
           '--compiler', str(root / '.local/goldengate-circt-tests/goldengate-circt'), '--output', str(output),
           '--baseline', '--target', 'chipyard.RocketConfig', '--jobs', '1', '--compile-timeout', '3600']
for platform in ['u200', 'u250', 'u280', 'corigin', 'v80', 'vcu118', 'f1', 'nitefury']:
    command += ['--platform', platform]
print('Reusing verified same-inventory Rocket input', key, flush=True)
raise SystemExit(subprocess.run(command).returncode)

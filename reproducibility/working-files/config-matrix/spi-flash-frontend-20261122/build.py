from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
from frontend_overlay import overlay
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parent = root / '.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
manifest = json.loads(parent.read_text())
frontend = Path(manifest['frontend'])
assert digest(frontend) == manifest['frontend_sha256']
source = out / 'SPIFlashBridge.scala'
cache = Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2')
boot = ':'.join(str(cache / 'org/scala-lang' / n / '2.13.10' / (n + '-2.13.10.jar'))
                for n in ['scala-compiler', 'scala-library', 'scala-reflect'])
plugin = cache / 'org/chipsalliance/chisel-plugin_2.13.10/6.7.0/chisel-plugin_2.13.10-6.7.0.jar'
classes = out / 'classes'
classes.mkdir(exist_ok=False)
inputs = {str(p): digest(p) for p in [source, frontend, parent, plugin, Path(__file__)]}
cmd = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx2G', '-cp', boot,
       'scala.tools.nsc.Main', '-classpath', str(frontend), '-Xplugin:' + str(plugin),
       '-d', str(classes), str(source)]
with (out / 'scalac.log').open('w') as log:
    result = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert all(digest(p) == h for p, h in inputs.items())
record = {'returncode': result.returncode, 'command': cmd, 'input_sha256': inputs,
          'inputs_unchanged': True, 'finished_utc': datetime.now(timezone.utc).isoformat()}
(out / 'build-result.json').write_text(json.dumps(record, indent=2) + '\n')
print('SPI adapter scalac', result.returncode, flush=True)
if result.returncode:
    print((out / 'scalac.log').read_text()[-6000:])
    raise SystemExit(result.returncode)
overlay(frontend, classes, out / 'frontend.jar', out / 'frontend-build.json')

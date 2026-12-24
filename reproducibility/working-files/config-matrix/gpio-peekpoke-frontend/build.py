from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
from frontend_overlay import overlay
import matrix

source = ROOT / 'generators/firechip/chip/src/main/scala'
files = [source / n for n in ['GPIOBridge.scala', 'FireSim.scala']]
before = {str(p): matrix.digest(p) for p in files}
java = str(ROOT / '.conda-env/lib/jvm/bin/java')
base = Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2')
boot = ':'.join(str(base / 'org/scala-lang' / p / '2.13.10' / (p + '-2.13.10.jar'))
                for p in ['scala-compiler', 'scala-library', 'scala-reflect'])
plugin = base / 'org/chipsalliance/chisel-plugin_2.13.10/6.7.0/chisel-plugin_2.13.10-6.7.0.jar'
frontend = ROOT / '.local/config-matrix/cloned-trace/frontend.jar'
classes = work / 'classes'
classes.mkdir(exist_ok=True)
command = [java, '-Xmx2G', '-cp', boot, 'scala.tools.nsc.Main', '-classpath', str(frontend),
           '-Xplugin:' + str(plugin), '-d', str(classes)] + list(map(str, files))
with (work / 'scalac.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
matrix.write_json(work / 'scalac.json', {'command': command, 'returncode': result.returncode,
                  'source_sha256': before, 'frontend_sha256': matrix.digest(frontend),
                  'plugin_sha256': matrix.digest(plugin)})
print('GPIO frontend scalac', result.returncode, flush=True)
assert all(matrix.digest(p) == h for p, h in before.items())
if result.returncode:
    print((work / 'scalac.log').read_text()[-5000:], flush=True)
    raise SystemExit(result.returncode)
overlay(frontend, classes, work / 'frontend.jar', work / 'frontend-build.json')

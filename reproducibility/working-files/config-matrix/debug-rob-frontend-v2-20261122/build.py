from pathlib import Path
import json,hashlib,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));from frontend_overlay import overlay
parent=root/'.local/config-matrix/spi-public-frontend-20261122/inventory.json';manifest=json.loads(parent.read_text());base=Path(manifest['frontend']);cache=Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2')
boot=':'.join(str(cache/'org/scala-lang'/p/'2.13.10'/(p+'-2.13.10.jar')) for p in ['scala-compiler','scala-library','scala-reflect']);plugin=cache/'org/chipsalliance/chisel-plugin_2.13.10/6.7.0/chisel-plugin_2.13.10-6.7.0.jar'
classes=out/'classes';classes.mkdir(exist_ok=True)
cmd=[manifest['java'],'-Xmx2G','-cp',boot,'scala.tools.nsc.Main','-classpath',str(base),'-Xplugin:'+str(plugin),'-d',str(classes),*map(str,sorted((out/'source').glob('*.scala')))]
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
files=[Path(__file__),parent,base,plugin,*sorted((out/'source').glob('*.scala'))]
pins={str(p):D(p) for p in files}
assert D(base)==manifest['frontend_sha256']
with (out/'scalac.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
(out/'build-result.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode,'input_sha256':pins,'inputs_unchanged':all(D(p)==h for p,h in pins.items())},indent=2)+'\n');print('Source DebugROB frontend scalac',r.returncode,flush=True)
if r.returncode:sys.exit(r.returncode)
overlay(base,classes,out/'frontend.jar',out/'frontend-build.json')

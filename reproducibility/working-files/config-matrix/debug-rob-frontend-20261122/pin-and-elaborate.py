from pathlib import Path
import copy,hashlib,json,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text())
parent=root/'.local/config-matrix/spi-public-frontend-20261122/inventory.json';manifest=copy.deepcopy(load(parent));verify_sources(manifest)
# Recompile into a fresh directory under complete source pins, then require
# byte identity with every class already published in the immutable overlay.
files=[Path(__file__),out/'prepare.py',out/'build.py',*sorted((out/'source').glob('*.scala')),root/'generators/rocket-chip/src/main/scala/rocket/DebugROB.scala',root/'generators/firechip/chip/src/main/scala/FireSim.scala',parent,Path(manifest['frontend'])]
pins={str(p):D(p) for p in files};cmd=load(out/'build-result.json')['command'];classes=out/'checked-classes';classes.mkdir(exist_ok=False);cmd[cmd.index('-d')+1]=str(classes)
with (out/'scalac-pinned.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert all(D(f)==h for f,h in pins.items());assert r.returncode==0
layer=load(out/'frontend-build.json');actual={str(p.relative_to(classes)):D(p) for p in classes.rglob('*.class')};assert actual==layer['class_sha256']
proof={'returncode':0,'inputs_unchanged':True,'command':cmd,'input_sha256':pins,'class_sha256':actual,'classes_identical_to_published_overlay':True};matrix.write_json(out/'build-pinned-result.json',proof)
manifest.update(frontend=layer['frontend'],frontend_sha256=layer['frontend_sha256'],parent_inventory={'path':str(parent),'sha256':D(parent)})
manifest['frontend_layer_evidence'].update({str(p):D(p) for p in [out/'frontend-build.json',out/'build-pinned-result.json']})
for p in files:
 if p.suffix in ['.scala','.py'] and p.is_relative_to(root):manifest['sources'][str(p.relative_to(root))]=D(p)
targets=['chipyard.ShuttleCosimConfig','chipyard.Shuttle3WideCosimConfig','chipyard.dmiShuttleCosimConfig','chipyard.GENV256D128ShuttleCosimConfig','chipyard.MINV128D64RocketCosimConfig']
changes={}
for t in manifest['targets']:
 if t['name'] in targets:
  before=t['configs'];t['configs']=['configmatrix.WithSourceDebugROBHostBridge']+before;t['adaptation']+=' Original DebugROB source-backed shim contract: captured posedge trace/WB, native unreset pop registers, falling-edge source callbacks and fastest-reference single-cycle coordinator. Requires runtime/source-fidelity and clock-group audits; native compilation alone is not runtime support.';changes[t['name']]={'before':before,'after':t['configs']}
assert set(changes)==set(targets)
manifest['source_specific_adaptations'].update(changes);manifest['scope']+=' Conditional original DebugROB factory dispatch for five original DPI targets. All parent records retained. Full runtime and fidelity proofs pending.'
matrix.write_json(out/'inventory.json',manifest)
compiler=load(root/'.local/config-matrix/hls-external-dependencies-v2-20261122/compiler.json')
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(out/'inventory.json'),'--compiler',compiler['path'],'--output',str(out/'native-first'),'--target','chipyard.ShuttleCosimConfig','--baseline','--platform','f2','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
matrix.write_json(out/'launch-first.json',{'status':'running','command':cmd,'input_sha256':{str(out/'inventory.json'):D(out/'inventory.json')},'full_matrix_complete':False})
with (out/'native-first.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
matrix.write_json(out/'terminal-first.json',{'command':cmd,'returncode':r.returncode,'full_matrix_complete':False});print('First original Shuttle source DebugROB native result',r.returncode,flush=True)

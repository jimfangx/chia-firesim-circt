from pathlib import Path
import json,subprocess,hashlib,shutil,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
parent=root/'.local/config-matrix/debug-rob-frontend-v2-20261122';inventory=parent/'inventory.json';manifest=json.loads(inventory.read_text())
compiler=json.loads((root/'.local/config-matrix/source-wiring-20261122/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
# Retain the exact first frontend elaboration as an explicit shared-cache
# input. No source field, target configuration or FIRRTL is edited.
reused=[]
for old in (parent/'native-first/inputs').iterdir():
 if not old.is_dir():continue
 d=json.loads((old/'result.json').read_text());assert d['status']=='elaborated'
 dest=out/'inputs'/old.name;dest.parent.mkdir(exist_ok=True);shutil.copytree(old,dest)
 assert all(matrix.digest(dest/n)==h for n,h in d['products'].items());reused.append({'original':str(old),'copy':str(dest),'original_receipt_sha256':matrix.digest(old/'result.json')})
targets=['chipyard.ShuttleCosimConfig','chipyard.Shuttle3WideCosimConfig','chipyard.dmiShuttleCosimConfig','chipyard.GENV256D128ShuttleCosimConfig','chipyard.MINV128D64RocketCosimConfig']
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--platform','f2','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for target in targets:cmd+=['--target',target]
pins={str(p):matrix.digest(p) for p in [Path(__file__),inventory,parent/'build-result.json',parent/'frontend-build.json']}
record={'status':'running','compiler':compiler,'command':cmd,'input_sha256':pins,'reused_frontend_inputs':reused,'scope':'Five exact original DebugROB targets with conditional source-backed shims; current native source/sink wiring compiler. Source phase/component and nonadapter-core proofs are separate. Full host coordinator/runtime support remains pending even if native compilation passes.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(f)==h for f,h in pins.items());matrix.write_json(out/'launch.json',record)
save()
with (out/'native.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['native_returncode']=r.returncode;summary=json.loads((out/'summary.json').read_text());record['native_counts']=summary['counts'];save()
print('Source DebugROB all5 original F2 native selection',r.returncode,summary['counts'],flush=True)
assert r.returncode==0 and summary['counts']=={'compiled':5} and summary['selection_complete']
cmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
with (out/'sdk.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(sdk_returncode=r.returncode,all_invocations_finished=True);save();assert r.returncode==0
record['status']='passed_native_and_sdk';save()

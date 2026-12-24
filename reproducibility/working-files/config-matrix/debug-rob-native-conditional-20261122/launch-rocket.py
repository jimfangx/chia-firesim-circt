from pathlib import Path
import json,subprocess,sys,shutil
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
load=lambda p:json.loads(Path(p).read_text());parent=root/'.local/config-matrix/debug-rob-frontend-v2-20261122';inventory=parent/'inventory.json';manifest=load(inventory);target=next(t for t in manifest['targets'] if t['name']=='chipyard.MINV128D64RocketCosimConfig')
compiler=load(root/'.local/config-matrix/source-wiring-hoist-20261122/compiler.json');assert matrix.digest(compiler['path'])==compiler['sha256'];key=matrix.input_identity(manifest,target)
original=root/'.local/config-matrix/debug-rob-native-wiring-20261122/inputs'/key;receipt=load(original/'result.json');assert receipt['status']=='elaborated';destination=out/'inputs'/key;destination.parent.mkdir(exist_ok=True);shutil.copytree(original,destination);assert all(matrix.digest(destination/n)==h for n,h in receipt['products'].items())
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--target',target['name'],'--baseline','--platform','f2','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
record={'status':'running','command':cmd,'compiler':compiler,'source_receipt_sha256':matrix.digest(original/'result.json'),'source_input':str(original),'full_matrix_complete':False}
matrix.write_json(out/'launch-rocket.json',record)
with (out/'native-rocket.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(returncode=r.returncode,summary=load(out/'summary.json'));matrix.write_json(out/'launch-rocket.json',record);print('Original Rocket DebugROB native fanout recovery',r.returncode,record['summary']['counts'],flush=True)
assert r.returncode==0 and record['summary']['counts']=={'compiled':1}

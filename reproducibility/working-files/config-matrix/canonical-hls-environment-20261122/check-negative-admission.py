from pathlib import Path
import copy,hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
base=json.loads((out/'environment.json').read_text());folder=out/'negative-admission';folder.mkdir(exist_ok=False)
parent=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json';tool=root/'automation/config_matrix/hls_environment.py';cases=[]
for name in ['source-drift','generated-drift','launcher-drift','failed-generation']:
 env=copy.deepcopy(base)
 if name in ['source-drift','generated-drift']:
  key='input_sha256' if name=='source-drift' else 'generated_sha256';env[key][next(iter(env[key]))]='0'*64
 elif name=='launcher-drift':env['java_launcher_sha256']='0'*64
 else:env['status']='generation_failed'
 manifest=folder/(name+'.json');manifest.write_text(json.dumps(env,indent=2)+'\n');destination=folder/(name+'-inventory.json')
 cmd=['python3',str(tool),'inventory','--parent',str(parent),'--environment',str(manifest),'--output',str(destination)]
 with (folder/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode!=0 and not destination.exists(),name
 cases.append({'name':name,'command':cmd,'returncode':r.returncode,'no_inventory_published':True,'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest()})
record={'status':'passed','negative_cases':cases,'original_environment_preserved':json.loads((out/'environment.json').read_text())==base,'tool_sha256':hashlib.sha256(tool.read_bytes()).hexdigest(),'scope':'Inventory admission rejects source/generated RTL/launcher hash drift and failed vendor generation before publishing an inventory. Only private copied manifests changed; original source and generated RTL untouched.'}
(folder/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Four HLS environment admission negatives rejected before publication',flush=True)

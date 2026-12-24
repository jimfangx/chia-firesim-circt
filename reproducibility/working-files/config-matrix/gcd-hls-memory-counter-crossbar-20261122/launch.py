from pathlib import Path
from datetime import datetime,timezone
import json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json';manifest=json.loads(inventory.read_text())
compiler=json.loads((root/'.local/config-matrix/blackbox-path-resources-v2-20261122/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
parent=root/'.local/config-matrix/gcd-hls-toolchain-20261122';record=json.loads((parent/'elaboration-results.json').read_text());step=next(s for s in record['elaborations'] if s['name']=='firesim-harness')
assert step['returncode']==0 and step['frontend_sha256']==manifest['frontend_sha256']
target=next(t for t in manifest['targets'] if t['name']=='chipyard.GCDHLSRocketConfig');source=parent/'firesim-harness'
assert all(matrix.digest(source/p)==h for p,h in step['products'].items())
destination=out/'inputs'/matrix.input_identity(manifest,target);destination.parent.mkdir(exist_ok=True);shutil.copytree(source,destination)
matrix.write_json(destination/'result.json',dict(step,status='elaborated',input_schema=matrix.INPUT_SCHEMA,paired_source_receipt=str(parent/'elaboration-results.json'),paired_source_receipt_sha256=matrix.digest(parent/'elaboration-results.json')))
memories=[s for s in manifest['axes']['memory'] if s];assert len(memories)==14
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--target',target['name'],'--platform','f2','--platform','vitis','--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for value in memories:cmd+=['--axis','memory='+value]
for value in manifest['axes']['counter']:cmd+=['--axis','counter='+value]
for value in manifest['axes']['asserts']:cmd+=['--axis','asserts='+value]
inputs={str(p):matrix.digest(p) for p in [Path(__file__),inventory,parent/'elaboration-results.json',root/'.local/config-matrix/gcd-hls-platforms-20261122/verification-f2-vitis.json']+[root/'automation/config_matrix'/n for n in ['chipyard_matrix.py','matrix.py','control_matrix.py','extended_matrix.py','verify_sdk.py']]}
plan={'command':cmd,'compiler':compiler,'input_sha256':inputs,'planned_cells':168,'memory_profiles':14,'counter_modes':3,'assertion_modes':2,'started_utc':datetime.now(timezone.utc).isoformat(),'all_invocations_finished':False,'scope':'Original HLS Rocket target across fourteen actual FASED memory profiles, three counter modes, two assertion modes and F2/Vitis. Original target, vendor RTL top/helper and bridge constructors retained. Compilation/SDK/resource evidence required; selecting counters alone does not establish nonempty synthesized counters. RAM/threading/ILA/other axes remain separate.','full_matrix_complete':False}
matrix.write_json(out/'launch.json',plan)
with (out/'run.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
plan['native_returncode']=r.returncode
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
with (out/'sdk.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
plan.update(sdk_command=sdk,sdk_returncode=s.returncode,all_invocations_finished=True)
assert all(matrix.digest(p)==h for p,h in inputs.items())
matrix.write_json(out/'terminal.json',plan);print('Original HLS168cell crossbar terminal',r.returncode,s.returncode,flush=True)
raise SystemExit(r.returncode or s.returncode)

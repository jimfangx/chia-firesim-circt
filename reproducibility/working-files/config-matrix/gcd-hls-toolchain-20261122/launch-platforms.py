from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');base=Path(__file__).resolve().parent
out=root/'.local/config-matrix/gcd-hls-platforms-20261122';out.mkdir(exist_ok=False)
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
manifest=json.loads(inventory.read_text());target=next(t for t in manifest['targets'] if t['name']=='chipyard.GCDHLSRocketConfig')
compiler=json.loads((root/'.local/config-matrix/blackbox-path-resources-v2-20261122/compiler.json').read_text())
assert matrix.digest(compiler['path'])==compiler['sha256']
fidelity=base/'target-fidelity.json';assert json.loads(fidelity.read_text())['status']=='passed'
parent=base/'elaboration-results.json';elabs=json.loads(parent.read_text())
step=next(s for s in elabs['elaborations'] if s['name']=='firesim-harness');assert step['returncode']==0
source=base/'firesim-harness';assert all(matrix.digest(source/n)==h for n,h in step['products'].items())
destination=out/'inputs'/matrix.input_identity(manifest,target);destination.parent.mkdir(exist_ok=True);shutil.copytree(source,destination)
receipt=dict(step,status='elaborated',input_schema=matrix.INPUT_SCHEMA,paired_source_receipt=str(parent),paired_source_receipt_sha256=matrix.digest(parent))
matrix.write_json(destination/'result.json',receipt)
command=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--target',target['name'],'--baseline','--jobs','1','--java-heap','8G','--elaboration-timeout','604800','--compile-timeout','604800']
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
inputs={str(p):matrix.digest(p) for p in [inventory,parent,fidelity,Path(__file__)]+[root/'automation/config_matrix'/n for n in ['chipyard_matrix.py','matrix.py','extended_matrix.py','control_matrix.py','verify_sdk.py']]}
record={'compiler':compiler,'frontend_sha256':manifest['frontend_sha256'],'input_sha256':inputs,'phases':[],'all_invocations_finished':False,'started_utc':datetime.now(timezone.utc).isoformat(),'scope':'Original GCDHLSRocketConfig across all ten platforms, unchanged original target and exact original C++/Tcl-generated HLS top+helper sources. Resource closure verification remains a separate required sidecar. Initial older compiler probe omitted HLS files and is not credited here.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in inputs.items());matrix.write_json(out/'launch-results.json',record)
save()
for name,extra in [('f2-vitis',['--platform','f2','--platform','vitis']),('all-platforms',[])]:
 print('Original HLS platform compilation starting',name,flush=True)
 with (out/('run-'+name+'.log')).open('w') as log:r=subprocess.run(command+extra,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'summary.json').exists():shutil.copy2(out/'summary.json',out/('summary-'+name+'.json'))
 with (out/('sdk-'+name+'.log')).open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'sdk/verification.json').exists():shutil.copy2(out/'sdk/verification.json',out/('sdk-'+name+'.json'))
 record['phases'].append({'name':name,'command':command+extra,'native_returncode':r.returncode,'sdk_command':sdk,'sdk_returncode':s.returncode});save()
 print('Original HLS platform compilation terminal',name,r.returncode,s.returncode,flush=True)
 if r.returncode or s.returncode:raise SystemExit(r.returncode or s.returncode)
record['all_invocations_finished']=True;save()

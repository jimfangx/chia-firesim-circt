from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=json.loads((root/'.local/config-matrix/blackbox-path-resources-v2-20261122/compiler.json').read_text());assert D(compiler['path'])==compiler['sha256']
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
impact=root/'.local/config-matrix/blackbox-path-impact-20261122/verification.json';old=json.loads(impact.read_text())
targets=sorted({r['target'] for r in old['path_source_rows'] if r['resource_audit']['status']=='resource_gap'})
assert targets==['chipyard.AES256ECBRocketConfig','chipyard.IbexConfig','chipyard.LargeNVDLARocketConfig','chipyard.SmallNVDLARocketConfig'],targets
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--java-heap','8G','--elaboration-timeout','604800','--compile-timeout','604800']
for target in targets:cmd+=['--target',target]
inputs={str(p):D(p) for p in [Path(__file__),inventory,impact]+[root/'automation/config_matrix'/n for n in ['chipyard_matrix.py','matrix.py','control_matrix.py','extended_matrix.py','verify_sdk.py']]}
record={'compiler':compiler,'command':cmd,'targets':targets,'planned_cells':40,'input_sha256':inputs,'started_utc':datetime.now(timezone.utc).isoformat(),'all_invocations_finished':False,'scope':'Fresh elaborations and native/SDK cells for all four target families affected by missing path resources in the audited earlier epoch. All ten platforms; original external RTL and source target retained. No earlier resource-incomplete passes credited to this epoch. Required resource closure and source target fidelity remain separate checks.','full_matrix_complete':False}
(out/'launch.json').write_text(json.dumps(record,indent=2)+'\n')
with (out/'run.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['native_returncode']=r.returncode
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
with (out/'sdk.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(sdk_command=sdk,sdk_returncode=s.returncode,all_invocations_finished=True)
assert all(D(p)==h for p,h in inputs.items())
(out/'terminal.json').write_text(json.dumps(record,indent=2)+'\n');print('All four path-source target families terminal',r.returncode,s.returncode,flush=True)
raise SystemExit(r.returncode or s.returncode)

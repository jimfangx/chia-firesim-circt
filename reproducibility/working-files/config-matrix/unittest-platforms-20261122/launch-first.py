from pathlib import Path
import json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import compare
inventory=root/'.local/config-matrix/unittest-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text())
source_root=root/'.local/config-matrix/unittest-fidelity-20261122';parent=json.loads((source_root/'elaboration-results.json').read_text())
compiler=json.loads((root/'.local/config-matrix/blackbox-path-resources-v2-20261122/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
completed={e['name']:e for e in parent['elaborations']};plans=[]
for t in manifest['targets']:
 if t['source_role']!='named_test_configuration':continue
 short=t['name'].rsplit('.',1)[-1]
 if not all(short+'-'+suffix in completed for suffix in ['original','firesim']):continue
 original,adapted=[completed[short+'-'+s] for s in ['original','firesim']]
 assert original['returncode']==adapted['returncode']==0
 result=compare(Path(original['output'])/'FireSim.fir',Path(adapted['output'])/'FireSim.fir','TestHarness')
 assert result['status']=='passed',(short,result['changed_definitions'])
 directory=out/'fidelity';directory.mkdir(exist_ok=True)
 matrix.write_json(directory/(short+'.json'),result)
 snapshot=directory/(short+'-source.json');matrix.write_json(snapshot,{'original':original,'firesim':adapted,'frontend_sha256':parent['frontend_sha256']})
 destination=out/'inputs'/matrix.input_identity(manifest,t);destination.parent.mkdir(exist_ok=True);shutil.copytree(adapted['output'],destination)
 assert all(matrix.digest(destination/n)==h for n,h in adapted['products'].items())
 matrix.write_json(destination/'result.json',dict(adapted,status='elaborated',input_schema=matrix.INPUT_SCHEMA,frontend_sha256=parent['frontend_sha256'],paired_source_receipt=str(snapshot),paired_source_receipt_sha256=matrix.digest(snapshot)))
 plans.append(t['name']);print('Original unit test target admitted',short,result['identical_reachable_definitions'],'definitions unchanged',flush=True)
assert len(plans)>0
cmd=['python3',str(root/'automation/config_matrix/unittest_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--platform','f2','--platform','vitis','--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for target in plans:cmd+=['--target',target]
record={'command':cmd,'targets':plans,'compiler':compiler,'planned_cells':2*len(plans),'all_invocations_finished':False,'scope':'First completed original-preserving named unit-test configurations F2/Vitis baseline; all remaining named/selectors, options and platforms remain pending.','full_matrix_complete':False}
matrix.write_json(out/'launch-first.json',record)
with (out/'run-first.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['native_returncode']=r.returncode
if (out/'summary.json').exists():shutil.copy2(out/'summary.json',out/'summary-first.json')
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
with (out/'sdk-first.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
if (out/'sdk/verification.json').exists():shutil.copy2(out/'sdk/verification.json',out/'sdk-first.json')
record.update(sdk_command=sdk,sdk_returncode=s.returncode,all_invocations_finished=True)
matrix.write_json(out/'terminal-first.json',record);print('Initial source-original unit-test F2/Vitis native+SDK terminal',r.returncode,s.returncode,flush=True)
raise SystemExit(r.returncode or s.returncode)

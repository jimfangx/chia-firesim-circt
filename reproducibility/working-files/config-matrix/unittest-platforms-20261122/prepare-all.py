from pathlib import Path
import json,shutil,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import compare
inventory=root/'.local/config-matrix/unittest-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text())
parent_path=root/'.local/config-matrix/unittest-fidelity-20261122/elaboration-results.json';parent=json.loads(parent_path.read_text());assert parent['all_invocations_finished'] and len(parent['elaborations'])==32
entries={e['name']:e for e in parent['elaborations']};positive=[];incomplete=[];proofs=[]
for target in manifest['targets']:
 short=target['name'].rsplit('.',1)[-1];a,b=[entries[short+'-'+s] for s in ['original','firesim']]
 if a['returncode'] or b['returncode']:
  assert a['returncode']==b['returncode']==1
  logs={}
  for e in [a,b]:
   p=Path(e['output'])/'stdout.log';assert 'Key TestDurationMultiplier is not defined in Parameters' in p.read_text();logs[str(p)]=matrix.digest(p)
  incomplete.append({'target':target['name'],'missing_source_key':'freechips.rocketchip.unittest.TestDurationMultiplier','original_and_firesim_fail_identically':True,'log_sha256':logs,'classification':'requires_parameter_composition_not_native_failure','source_default_invented':False})
  continue
 for e in [a,b]:assert all(matrix.digest(Path(e['output'])/n)==h for n,h in e['products'].items())
 result=compare(Path(a['output'])/'FireSim.fir',Path(b['output'])/'FireSim.fir','TestHarness');assert result['status']=='passed',(short,result['changed_definitions'])
 p=out/'fidelity'/(short+'.json');p.parent.mkdir(exist_ok=True)
 if p.exists():assert json.loads(p.read_text())==result
 else:matrix.write_json(p,result)
 snapshot=out/'fidelity'/(short+'-source.json');value={'original':a,'firesim':b,'frontend_sha256':parent['frontend_sha256']}
 if snapshot.exists():assert json.loads(snapshot.read_text())==value
 else:matrix.write_json(snapshot,value)
 destination=out/'inputs'/matrix.input_identity(manifest,target)
 if not destination.exists():
  destination.parent.mkdir(exist_ok=True);shutil.copytree(b['output'],destination)
  matrix.write_json(destination/'result.json',dict(b,status='elaborated',input_schema=matrix.INPUT_SCHEMA,frontend_sha256=parent['frontend_sha256'],paired_source_receipt=str(snapshot),paired_source_receipt_sha256=matrix.digest(snapshot)))
 assert all(matrix.digest(destination/n)==h for n,h in b['products'].items())
 positive.append(target['name']);proofs.append({'target':target['name'],'identical_original_harness_definitions':result['identical_reachable_definitions'],'proof':str(p),'proof_sha256':matrix.digest(p)})
 print(short,result['identical_reachable_definitions'],'source definitions preserved',flush=True)
assert len(positive)==12 and len(incomplete)==4
record={'status':'passed','complete_original_compositions':positive,'parameter_incomplete_original_selectors':incomplete,'complete_original_harness_fidelity':proofs,'input_sha256':{str(p):matrix.digest(p) for p in [Path(__file__),inventory,parent_path]},'scope':'Every16noarg UnitTest Config attempted on both original and FireSim harnesses.12complete original compositions retain every reachable TestHarness definition.4selectors lack the same TestDurationMultiplier key in both original and adapted attempts; no duration inferred or native pass claimed. Argument-taking WithTestDuration remains a separate composition fragment. Full native platform/option coverage still incomplete.','full_matrix_complete':False}
matrix.write_json(out/'source-verification.json',record);print('12source-complete compositions;4original parameter-incomplete selectors kept explicit',flush=True)

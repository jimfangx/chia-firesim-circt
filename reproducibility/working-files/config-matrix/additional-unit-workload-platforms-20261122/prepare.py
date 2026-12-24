from pathlib import Path
import json,shutil,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
from hardware_fidelity import compare
inventory=root/'.local/config-matrix/additional-unit-inventory-workload-20261122/inventory.json';manifest=json.loads(inventory.read_text());verify_sources(manifest)
parent_file=root/'.local/config-matrix/additional-unit-fidelity-20261122/elaboration-results.json';parent=json.loads(parent_file.read_text());assert parent['all_invocations_finished'] and len(parent['elaborations'])==24
entries={e['name']:e for e in parent['elaborations']}
functional={'radiance.unittest.TensorUnitTestConfig','testchipip.test.TestChipUnitTestConfig','testchipip.test.WithTestChipUnitTests'}
proofs=[];incomplete=[];host=[];purpose=[]
for target in manifest['targets']:
 short=target['name'].rsplit('.',1)[-1];a,b=[entries[short+'-'+s] for s in ['original','firesim']]
 if a['returncode'] or b['returncode']:
  assert a['returncode']==b['returncode']==1
  logs={}
  for e in [a,b]:
   p=Path(e['output'])/'stdout.log';assert 'Key TestDurationMultiplier is not defined in Parameters' in p.read_text();logs[str(p)]=matrix.digest(p)
  incomplete.append({'target':target['name'],'missing_source_key':'radiance.unittest.TestDurationMultiplier','original_and_firesim_fail_identically':True,'log_sha256':logs,'classification':'requires_parameter_composition_not_native_failure','source_default_invented':False});continue
 for e in [a,b]:assert all(matrix.digest(Path(e['output'])/n)==h for n,h in e['products'].items())
 adapted=Path(manifest['source_workload_freezes'][target['name']]['preserved_adapted_fir']) if target['name'] in manifest['source_workload_freezes'] else Path(b['output'])/'FireSim.fir'
 result=compare(Path(a['output'])/'FireSim.fir',adapted,'TestHarness');assert result['status']=='passed',(short,result['changed_definitions'])
 p=out/'fidelity'/(short+'.json');p.parent.mkdir(exist_ok=True)
 if p.exists():assert json.loads(p.read_text())==result
 else:matrix.write_json(p,result)
 entry={'target':target['name'],'identical_original_harness_definitions':result['identical_reachable_definitions'],'proof':str(p),'proof_sha256':matrix.digest(p)}
 if target['name'] not in functional:
  if 'SynthesisDummy' in short:
   entry.update(classification='source_vlsi_purpose_assessment_pending_not_native_pass',reason='Original Config source calls these synthesis dummies; DummyCoalescer is explicitly a VLSI-flow harness. Its original completion counter has a later dataSum assignment overriding its decrement. Preserve source and assess purpose before admitting a functional FireSim workload. No native failure or universal compiler exclusion claimed.')
   purpose.append(entry)
  else:
   entry.update(classification='faithful_host_adaptation_pending_not_native_failure',reason='Independent absolute-clock generators and period monitors retained.' if 'ClockUtil' in short else 'Original SimMemTrace driver/logger trace-file DPI stimulus retained.')
   host.append(entry)
  continue
 if target['name'] not in manifest['source_workload_freezes']:
  destination=out/'inputs'/matrix.input_identity(manifest,target);assert not destination.exists();destination.parent.mkdir(exist_ok=True);shutil.copytree(b['output'],destination)
  matrix.write_json(destination/'result.json',dict(b,status='elaborated',input_schema=matrix.INPUT_SCHEMA,frontend_sha256=parent['frontend_sha256'],paired_source_receipt=str(p),paired_source_receipt_sha256=matrix.digest(p)))
  assert all(matrix.digest(destination/n)==h for n,h in b['products'].items())
 proofs.append(entry)
 print(short,result['identical_reachable_definitions'],'source definitions preserved; native candidate',flush=True)
assert {r['target'] for r in proofs}==functional and len(incomplete)==2 and len(host)==3 and len(purpose)==4
record={'status':'passed','complete_original_compositions':sorted(functional),'complete_original_harness_fidelity':proofs,'source_parameter_incomplete_selectors':incomplete,'source_host_adaptation_pending':host,'source_vlsi_purpose_assessment_pending':purpose,'input_sha256':{str(p):matrix.digest(p) for p in [Path(__file__),inventory,parent_file,root/'automation/config_matrix/hardware_fidelity.py',root/'generators/radiance/src/main/scala/radiance/memory/Coalescing.scala']},'scope':'All12additional noarg declarations source-paired:10complete original harnesses preserved and2original parameter-incomplete selectors retained. Native functional sweep starts with Tensor plus two originalTestChip recipes. Clock/trace host adaptation and4explicitVLSI-purpose assessments remain pending. All original TestChip random workload tables are preserved exactly; fresh native inputs must exercise the canonical workload runner before hashing. Other target statements/checks/durations/clocks are unchanged; no full matrix completion claim.','full_matrix_complete':False}
matrix.write_json(out/'source-verification-functional.json',record);print('Additional UnitTest source audit:3native candidates;3host adaptations;4VLSI purpose assessments;2parameter compositions',flush=True)

from pathlib import Path
from datetime import datetime,timezone
import hashlib,json

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=json.loads((out/'verification-partial.json').read_text())
assert base['status']=='selected_production_matrix_passed' and base['native_matrix_terminal'] and base['native_cells_at_snapshot']==26
assert digest(base['frozen_evidence_manifest'])==base['frozen_evidence_manifest_sha256']
manifest=Path(base['frozen_evidence_manifest']);snapshot=json.loads(manifest.read_text())
assert all(digest(manifest.parent/p)==h for p,h in snapshot['sha256'].items())
native=json.loads((manifest.parent/'native-results.json').read_text())
assert native['all_invocations_finished']and len(native['cases'])==26
platforms=sorted({c['platform']for c in native['cases']});assert len(platforms)==10
extras=[]
for name,expected in [('latency-pipe-llc-feature-printf',2),('latency-pipe-llc-combined-options',4)]:
 path=out.parent/name/'verification.json';r=json.loads(path.read_text());assert r['status']=='passed'and r['cells']==expected and r['compiler']['sha256']==base['compiler']['sha256']
 assert digest(r['compiler']['path'])==base['compiler']['sha256']
 assert digest(r['result_receipt'])==r['result_receipt_sha256']
 extras.append({'verification':str(path),'sha256':digest(path),'cells':expected,'scope':r['scope']})
record={**base,'status':'passed','scope':'Production LBP32R32WLLC4MB support: original LatencyPipe+LLC topology, original29-word programming schema, source runtime limits and typed per-model attachment/header paths. Selected32 whole-design cells+SDK across10platforms; actual emitted timing+MCR/Widget source comparisons;7legacy controls preserved. Entire Chipyard/configuration/platform crossbar remains incomplete.',
 'selected_whole_design_cells':32,'platforms':platforms,'additional_feature_verifications':extras,
 'new_target_architecture_changes':False,'full_matrix_complete':False,
 'additional_width_target_validation':{'output':str(out.parent/'latency-pipe-llc-width-targets'),'session_id':87017,'planned_cells':4,'terminal':False},
 'completed_utc':datetime.now(timezone.utc).isoformat()}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
status_path=root/'.local/config-matrix/status.json';status=json.loads(status_path.read_text())
status['latency_pipe_llc_production_work']={**record,'verification':str(out/'verification.json'),'verification_sha256':digest(out/'verification.json')}
if status['working_compiler']['sha256']!=base['compiler']['sha256']:
 status['previous_working_compiler_before_latency_pipe_llc']=status['working_compiler']
status['working_compiler']={**base['compiler'],'promoted':False,'verification':str(out/'verification.json'),
 'verification_sha256':digest(out/'verification.json'),'scope':'Validated LatencyPipe+LLC production checkpoint. Historical matrix rows remain pinned to their original compiler/frontend epochs; entire crossbar incomplete.'}
status['resolved_native_gaps'].append({'gap':'LBP32R32WLLC4MB unsupported CLI/native timing+MMIO profile',
 'compiler_sha256':base['compiler']['sha256'],'verification':str(out/'verification.json'),
 'scope':'Exact named profile now uses real LatencyPipe+LLC on all10platforms. Unknown numeric/compositional families still require inventory and validation.'})
status['next_observed_gap']={'gap':'Remaining full configuration crossbar and frontend adaptation failures',
 'followup_width_targets_session':87017,
 'known_frontend_gaps':['ChipBringupHostConfig: DecoupledInternalSyncPhitIO binder MatchError','Cloned64MegaBoomV3Config module-without-wrapper elaboration failure'],
 'other_pending':['Finish remaining original Rocket library baseline sweep.','Resolve/audit additional full frontend class declarations and parameterized configuration families.','Complete declared memory/counter/assert/printf/RAM/threading/ILA/NIC/ID/platform combinations; baseline timeouts remain unresolved measurements.'],
 'full_matrix_complete':False}
status['updated_utc']=record['completed_utc'];status_path.write_text(json.dumps(status,indent=2)+'\n')
print('Validated LP+LLC production checkpoint:32selected full-design+SDK cells,10platforms; full goal remains active',flush=True)

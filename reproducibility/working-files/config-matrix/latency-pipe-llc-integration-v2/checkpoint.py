from pathlib import Path
from datetime import datetime,timezone
import collections,hashlib,json,shutil

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads((out/p).read_text())
build=load('build-result.json');compiler=load('compiler.json')
assert build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved']
assert digest(compiler['path'])==compiler['sha256']
snapshot=load('source-snapshot/manifest.json')
assert all(digest(out/'source-snapshot'/p)==h for p,h in snapshot['sha256'].items())
extension=load('rocc-reference/build-result.json')
assert extension['returncode']==0 and extension['inputs_unchanged'] and extension['protected_preserved']
for p,h in build['source_sha256'].items():
 if p.endswith('/test/Transforms/FASEDLatencyPipeTimingModelTest.cpp'):
  assert digest(p)==extension['source_sha256'][p]
 else:assert digest(p)==h
assert all(digest(p)==h for p,h in build['protected_sha256'].items())
assert load('ctest.json')['returncode']==0
assert digest(out/'LastTest.integration.log')==load('ctest.json')['last_test_sha256']
regression=load('regression-results.json')
assert regression['all_invocations_finished'] and len(regression['cases'])==7 and all(c['passed']for c in regression['cases'])
for case in regression['cases']:
 directory=Path(case['command'][case['command'].index('--output-dir')+1])
 assert all(digest(directory/n)==h for n,h in case['products'].items())
 assert all(digest(p)==h for p,h in case['input_sha256'].items())
for name in ['programming-components/verification.json','programming-production/verification.json',
             'programming-production-1/verification.json','core-rtl/verification.json',
             'rocc-core-rtl/verification.json','production-timing/verification.json']:
 assert load(name)['passed'],name
assert load('core-behavior-identity/verification.json')['status']=='passed'
for name in ['programming-components/verification.json','programming-production/verification.json','programming-production-1/verification.json']:
 for case in load(name)['cases']:
  assert case['native_catalogue_matches_source']
  assert all(digest(p)==h for p,h in case['input_sha256'].items())
for case in load('production-timing/verification.json')['cases']:
 assert all(digest(p)==h for p,h in case['input_sha256'].items())
assert len(load('production-timing/verification.json')['cases'])==2
now=datetime.now(timezone.utc);evidence=out/'evidence-snapshots'/now.strftime('%Y%m%dT%H%M%SZ');evidence.mkdir(parents=True)
native_bytes=(out/'native-results.json').read_bytes();native=json.loads(native_bytes)
assert all(c['status']=='compiled' and c['sdk_returncode']==0 and c['source_register_addresses_match'] for c in native['cases'])
assert native['compiler']==compiler
for case in native['cases']:
 directory=Path(case['command'][case['command'].index('--output-dir')+1])
 assert all(digest(directory/n)==h for n,h in case['products'].items())
 assert all(digest(p)==h for p,h in case['input_sha256'].items())
 assert all(digest(p)==h for p,h in case['sdk_input_sha256'].items())
(evidence/'native-results.json').write_bytes(native_bytes)
files=['build-result.json','compiler.json','ctest.json','LastTest.integration.log',
 'source-snapshot/manifest.json','regression-results.json','core-rtl/verification.json','core-rtl/driver.py',
 'core-behavior-identity/verification.json','rocc-reference/generation.json',
 'rocc-reference/build-result.json','rocc-core-rtl/verification.json','production-timing/verification.json',
 'programming-components/verification.json','programming-production/verification.json',
 'programming-production-1/verification.json','rocc-programming20/generation.json']
hashes={}
for name in files:
 p=out/name;dst=evidence/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst);hashes[name]=digest(dst)
hashes['native-results.json']=digest(evidence/'native-results.json')
(evidence/'manifest.json').write_text(json.dumps({'sha256':hashes,'scope':'Frozen scoped evidence and current matrix snapshot; running native-results file is not treated as immutable.'},indent=2)+'\n')
record={'status':'selected_production_designs_verified_matrix_running' if not native['all_invocations_finished'] else 'selected_production_matrix_passed',
 'compiler':compiler,'compiler_promoted':False,
 'scope':'LBP32R32WLLC4MB uses the original LatencyPipe+LLC timing topology,29-word per-model banks, constructor-sized runtime limits and live driver/header/control paths. Preserves original RoccExampleConfig main+external-MMIO regions at capacities32/20. Selected source/production proofs and current matrix snapshot; entire goal remains incomplete.',
 'focused_ctests_passed':5,'legacy_replays':7,
 'legacy_products':dict(collections.Counter(v for c in regression['cases']for v in c['classifications'].values())),
 'programming_component_capacities':[10,32],'actual_production_programming_capacities':[32,20],
 'actual_production_programming_cycles':sum(c['coverage']['cycles']for name in ['programming-production/verification.json','programming-production-1/verification.json']for c in load(name)['cases']),
 'actual_production_timing_cycles':sum(c['coverage']['cycles']for c in load('production-timing/verification.json')['cases']),
 'actual_production_timing_checks':sum(c['coverage']['checks']for c in load('production-timing/verification.json')['cases']),
 'timing_replays_not_credited_as_additional_matrix_cells':True,
 'native_cells_at_snapshot':len(native['cases']),'native_counts_at_snapshot':native.get('counts'),
 'planned_native_cells':26,'native_matrix_terminal':native['all_invocations_finished'],
 'native_session_id':12516,'extra_nonempty_printf_counter_cells_session_id':31777,
 'frozen_evidence_manifest':str(evidence/'manifest.json'),'frozen_evidence_manifest_sha256':digest(evidence/'manifest.json'),
 'full_matrix_complete':False,'completed_utc':now.isoformat()}
(out/'verification-partial.json').write_text(json.dumps(record,indent=2)+'\n')
status_path=root/'.local/config-matrix/status.json';status=json.loads(status_path.read_text())
status['latency_pipe_llc_production_work']={**record,'verification':str(out/'verification-partial.json'),
 'verification_sha256':digest(out/'verification-partial.json')}
status['next_observed_gap']={'gap':'Finish LatencyPipe+LLC all-platform/option validation, then remaining target/configuration gaps',
 'production_implementation_added':True,'candidate':compiler,'validation_remaining':True,
 'reference':str(out/'verification-partial.json'),'full_matrix_complete':False}
status['last_goal_turn_classification']={'classification':'progress','utc':now.isoformat(),
 'evidence':['Implemented production LatencyPipe+LLC profile;5focused suites pass including mixed capacities and native burst predicates.',
 'Actual emitted timing modules match original source for main-memory32 and externalMMIO20/32-beat geometry over85073cycles.',
 'Both actual production29-word banks and MCRFiles match original Widget publicAXI behavior over5678cycles.',
 'Seven legacy whole-design replays preserve88 products byte-identically and6 output-path-only.',
 'Current26-cell production validation remains active; additional actually instrumented printf-counter cases active.'],
 'full_matrix_complete':False}
status['updated_utc']=now.isoformat();status_path.write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps(record,indent=2),flush=True)

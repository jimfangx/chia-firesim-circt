from pathlib import Path
import datetime,gzip,hashlib,json,re,shutil
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-token';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(work/'compiler.json');assert sha(compiler['path'])==compiler['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-circt')
production=load(work/'production-verification.json');identity=load(work/'regression-identity.json');checks=load(work/'checks-results.json')
assert production['passed'] and identity['passed'] and compiler['sha256']==production['compiler_sha256']==identity['compiler_sha256']
assert identity['complete_compiles']==12 and identity['byte_identical_products']==135 and identity['relocated_resource_lists']==9
assert production['original_target_profile_cases']==10 and production['actual_independent_models']==32 and production['exact_constructor_replay_module_matches']==64 and production['production_payload_routes']==1472 and production['actual_wrapper_gate_cases']==262144
builder=root/'.local/goldengate-circt-tests/goldengate-fased-multi-token-test';assert sha(builder)==production['native_builder_sha256']
for row in production['rows']:
 for p,h in [(row['receipt'],row['receipt_sha256']),(row['source_receipt'],row['source_receipt_sha256']),(row['snapshot'],row['snapshot_sha256']),(row['report'],row['report_sha256'])]:assert sha(p)==h
 assert row['tool_sha256']==sha(builder)
assert len(checks)==22 and sum(d['returncode']==0 for d in checks)==12
assert all(d['returncode']==1 and 'multiple FASED AW-ingress pipelines are unsupported' in d['stderr_tail'] for d in checks if d['kind']=='progress')
rtl_path=root/'.local/goldengate-circt-tests/multi-fased-token-counters-source-rtl/verification.json';rtl=load(rtl_path)
assert rtl['passed'] and rtl['comparison_cycles']==96000 and rtl['host_cycles']==96004 and len(rtl['runs'])==4
assert rtl['native_test_sha256']==sha(builder)
cap32=next(r for r in rtl['runs'] if r['count']==8 and r['base']==32)
assert cap32['coverage']['cap32_full']>0
for row in rtl['runs']:
 for p,h in row['sha256'].items():assert sha(p)==h
 for key in ['full_samples','idle_samples','blocked_resets','independent_fires']:assert row['coverage'][key]>0
oracle=cpp/'test/Transforms/Inputs/MultiFASEDTokenCounters';provenance=load(oracle/'provenance.json');assert len(provenance['oracles'])==4
for p,h in provenance['source_sha256'].items():assert sha(root/p)==h
for row in provenance['oracles']:
 p=oracle/row['file'];assert sha(p)==row['sha256'] and hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==row['uncompressed_sha256']
logs={'token-ctest.log':['fased-token'],'counters-ctest.log':['fased-request-limits','fased-host-outstanding'],'final-focused-ctest.log':['fased-control-banks','control-address-decode','fased-header'],'final-replay-ctest.log':['fased-multi-token'],'source-cap32-ctest.log':['multi-fased-token-counters-source-rtl']}
for p,names in logs.items():
 for name in names:assert re.search(r'Test\s+#\d+:\s+goldengate-'+name+r'\s+\.+\s+Passed',(work/p).read_text()),(p,name)
assert '288 engines, 73728 gate cases, 115200 counter cases, eleven atomic rejections passed' in (work/'final-replay-ctest.log').read_text()
storage=load(work/'storage-verification.json');assert storage['passed'] and storage['linked_diagnostics']==52003 and storage['final_products_verified']==6805
assert sha(storage['journal'])==storage['journal_sha256']
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
frozen=work/('native-test-'+sha(builder))
if not frozen.exists():shutil.copy2(builder,frozen)
assert sha(frozen)==sha(builder)
implementation=['include/goldengate/FASEDModels.h','include/goldengate/FASEDGeometry.h','include/goldengate/FASEDTokenEngine.h','include/goldengate/FASEDRequestLimits.h','include/goldengate/FASEDControlBanks.h','lib/Transforms/FASEDTokenEngine.cpp','lib/Transforms/FASEDHostOutstanding.cpp','lib/Transforms/FASEDRequestLimits.cpp','lib/Transforms/FASEDIngressAWQueue.cpp','test/Transforms/FASEDTokenEngineTest.cpp','test/Transforms/FASEDMultiTokenTest.cpp','test/Transforms/MultiFASEDTokenCountersRTLTest.py','CMakeLists.txt']
evidence=['compiler.json','checks-results.json','regression-identity.json','production-verification.json','storage-verification.json','source-extraction.json','reference-scalac.json','reference-generations.json']+list(logs)
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'native_builder_sha256':sha(builder),'native_builder_frozen':str(frozen),'complete_current_regression_compiles':12,'byte_identical_products':135,'resource_lists_with_path_only_changes':9,'original_target_profile_progress_probes':10,'actual_independent_production_models':32,'production_constructor_replay_module_matches':64,'production_payload_routes':1472,'actual_production_wrapper_gate_cases':262144,'unit_combinations':80,'unit_engines':288,'unit_gate_cases':73728,'unit_counter_cases':115200,'unit_atomic_rejections':11,'unique_focused_ctest_suites_passed':8,'source_rtl_cases':4,'source_rtl_comparison_cycles':96000,'source_rtl_host_cycles':96004,'full_32_request_counter_observations':cap32['coverage']['cap32_full'],'source_rtl_scope':provenance['scope'],'source_rtl_build':provenance['source_build'],'source_rtl_verification':{'path':str(rtl_path),'sha256':sha(rtl_path)},'production_scope':'Ten real original-target/profile compiles pass independent token and host-counter construction, preserve all original bridge/clock constructors, and reject explicitly at multiple AW-ingress pipelines. These are progress probes, not complete simulator successes. Exact helper replay normalizes only identity and parser representation metadata; actual payload, handshake and clock/reset wiring are checked separately.','remaining_boundaries':['Multiple functional AW/W/AR ingress, ordering, credits and admission pipelines','Multiple timing, response, MMIO attachment and header pipelines','Independent host-memory masters, ID namespaces and routing','Remaining full target/profile/platform matrix, Vitis, FPGA-managed streams and banked models'],'full_multiple_fased_supported':False,'full_matrix_complete':False,'implementation_sha256':{p:sha(cpp/p) for p in implementation},'evidence':{p:{'path':str(work/p),'sha256':sha(work/p)} for p in evidence}}
(work/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

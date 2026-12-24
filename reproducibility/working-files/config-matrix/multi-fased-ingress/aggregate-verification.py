from pathlib import Path
import datetime,gzip,hashlib,json,re
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-ingress';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(work/'compiler.json');native=load(work/'native-test.json');assert sha(compiler['path'])==compiler['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-circt');assert sha(native['path'])==native['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-fased-multi-ingress-test')
build=load(work/'build-status.json');assert build['returncode']==0
for p,h in build['source_sha256'].items():assert sha(cpp/p)==h
production=load(work/'production-verification.json');identity=load(work/'regression-identity.json');checks=load(work/'checks-results.json');assert production['passed'] and identity['passed'] and compiler['sha256']==production['compiler_sha256']==identity['compiler_sha256']
assert production['original_target_profile_cases']==10 and production['actual_independent_models']==32 and production['exact_constructor_replay_module_matches']==256 and production['wrapper_route_matches']==192 and production['deadlock_context_paths_verified']==32
assert identity['complete_compiles']==12 and identity['byte_identical_products']==135 and identity['relocated_resource_lists']==9
assert len(checks)==22 and sum(d['returncode']==0 for d in checks)==12 and all(d['returncode']==1 and 'multiple FASED read-response pipelines are unsupported' in d['stderr_tail'] for d in checks if d['kind']=='progress')
for row in production['rows']:
 for p,h in [(row['receipt'],row['receipt_sha256']),(row['source_receipt'],row['source_receipt_sha256']),(row['snapshot'],row['snapshot_sha256']),(row['report'],row['report_sha256'])]:assert sha(p)==h
 assert row['tool_sha256']==native['sha256']
rtl_path=root/'.local/goldengate-circt-tests/multi-fased-ingress-source-rtl/verification.json';rtl=load(rtl_path);assert rtl['passed'] and rtl['comparison_cycles']==96000 and len(rtl['cases'])==4 and rtl['native_test_sha256']==native['sha256']
for row in rtl['cases']:
 for p,h in row['sha256'].items():assert sha(p)==h
 for key in ['stalls','independent','wide_ids','reset_busy','strict_aw','relaxed_aw']:assert row['coverage'][key]>0
oracle=cpp/'test/Transforms/Inputs/MultiFASEDIngress';provenance=load(oracle/'provenance.json');assert len(provenance['oracles'])==4
for p,h in provenance['source_sha256'].items():assert sha(root/p)==h
for row in provenance['oracles']:
 p=oracle/row['file'];assert sha(p)==row['sha256'] and hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==row['uncompressed_sha256']
assert '20 combinations, 72 models, 7 atomic rejections passed' in (work/'unit.log').read_text()
logs={'legacy-stages-ctest.log':['fased-ingress-'+n for n in ['aw','w','ar','credits','order','issue']],'final-ingress-ctest.log':['fased-multi-ingress','multi-fased-ingress-source-rtl'],'final-focused-ctest.log':['fased-ingress-w','fased-ingress-deadlock','fased-multi-token','fased-read-buffer']}
for p,names in logs.items():
 for name in names:assert re.search(r'Test\s+#\d+:\s+goldengate-'+name+r'\s+\.+\s+Passed',(work/p).read_text()),(p,name)
storage=load(work/'storage-verification.json');assert storage['passed'] and storage['linked_diagnostics']==44675 and sha(storage['journal'])==storage['journal_sha256']
archives=load(work/'storage-archive-verification.json');assert archives['passed'] and archives['archived_diagnostic_paths']==24352 and archives['unique_compressed_groups_verified']==16485 and sha(archives['journal'])==archives['journal_sha256']
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
implementation=['include/goldengate/FASEDModelStage.h','include/goldengate/FASEDGeometry.h']+['lib/Transforms/FASEDIngress'+n+'.cpp' for n in ['AWQueue','WQueue','ARQueue','Credits','Order','Issue','Deadlock']]+['lib/Transforms/FASEDReadBuffer.cpp','test/Transforms/FASEDMultiIngressTest.cpp','test/Transforms/FASEDMultiTokenTest.cpp','test/Transforms/MultiFASEDIngressRTLTest.py','test/MultiFASED.md','CMakeLists.txt']
evidence=['compiler.json','native-test.json','build-status.json','checks-results.json','regression-identity.json','production-verification.json','storage-verification.json','storage-archive-verification.json','storage-archive-roundtrip.json','reference-scalac.json','reference-generations.json','unit.log']+list(logs)
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'complete_regression_compiles':12,'byte_identical_products':135,'path_only_resource_lists':9,'original_target_profile_progress_probes':10,'actual_independent_production_models':32,'production_exact_helper_body_matches':256,'production_wrapper_route_matches':192,'production_deadlock_context_paths_verified':32,'unit_combinations':20,'unit_models':72,'unit_exact_helper_body_matches':576,'unit_wrapper_route_matches':432,'unit_atomic_rejections':7,'unique_focused_ctest_suites_passed':11,'source_rtl_cases':4,'source_rtl_comparison_cycles':96000,'source_rtl_scope':rtl['scope'],'source_rtl_verification':{'path':str(rtl_path),'sha256':sha(rtl_path)},'source_build_scope':provenance['source_scope'],'archived_non_product_diagnostics':archives['archived_diagnostic_paths'],'archive_restore_command':archives['restoration'],'storage_validation_scope':'Deduplication was checked before compression; archived original diagnostic paths can be restored with their bytes, metadata and sharing. All affected final products were checked again after compression.','production_scope':'Original QuadChannelRocket, MempressRocket and both multi-chiplet Rocket families pass complete independent ingress through original deadlock checks, preserving original bridge/clock constructors. All explicitly reject at multiple read-response pipelines; these are progress probes, not full simulator compile successes.','remaining_boundaries':['Multiple read/write response, timing, control attachment and header pipelines','Independent host-memory masters, ID namespaces and routing','Remaining full target/profile/platform matrix, Vitis, FPGA-managed streams and banked models'],'full_multiple_fased_supported':False,'full_matrix_complete':False,'implementation_sha256':{p:sha(cpp/p) for p in implementation},'evidence':{p:{'path':str(work/p),'sha256':sha(work/p)} for p in evidence}}
(work/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

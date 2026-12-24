from pathlib import Path
import datetime,gzip,hashlib,json,re
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-egress';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(w/'compiler.json');native=load(w/'native-test.json');assert sha(compiler['path'])==compiler['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-circt');assert sha(native['path'])==native['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-fased-multi-egress-test')
build=load(w/'build-status.json');assert build['returncode']==0
for p,h in build['source_sha256'].items():assert sha(cpp/p)==h
identity=load(w/'regression-identity.json');production=load(w/'production-verification.json');checks=load(w/'validated/checks-results.json');assert identity['passed'] and production['passed'] and identity['compiler_sha256']==production['compiler_sha256']==compiler['sha256']
assert identity['complete_compiles']==12 and identity['byte_identical_products']==135 and identity['relocated_resource_lists']==9
assert production['original_target_profile_probes']==10 and production['actual_models']==32 and production['response_releaser_models']==16 and production['exact_helper_body_matches']==112 and production['wrapper_route_matches']==112 and production['unique_live_helper_paths']==112
assert len(checks)==22 and sum(d['returncode']==0 for d in checks)==12
for row in checks:
 if row['kind']=='progress':
  dram=row['settings']['memory'].startswith(('FCFS','FRFCFS'));expected='multiple FASED DRAM timing pipelines are unsupported' if dram else 'multiple FASED timing pipelines are unsupported';assert row['returncode']==1 and expected in row['stderr_tail'] and len(row['debug_snapshots'])==(1 if dram else 2)
for r in production['rows']:
 for p,h in [(r['receipt'],r['receipt_sha256']),(r['source_receipt'],r['source_receipt_sha256']),(r['snapshot'],r['snapshot_sha256']),(r['report'],r['report_sha256'])]:assert sha(p)==h
 assert r['tool_sha256']==native['sha256']
reproduction=load(w/'source-rtl-reproduction.json');assert reproduction['passed'] and reproduction['final_builder_sha256']==native['sha256'] and reproduction['comparison_cycles_bound_to_final_builder']==96000
rtl=load(reproduction['original_verification']);assert sha(reproduction['original_verification'])==reproduction['original_verification_sha256'];assert rtl['passed'] and rtl['native_test_sha256']==reproduction['original_builder_sha256'] and rtl['comparison_cycles']==96000 and len(rtl['cases'])==4 and rtl['native_rtl_emitter'] and rtl['independent_host_payload_and_timing_plan_scoreboard']
for case,replay in zip(rtl['cases'],reproduction['cases']):
 assert case['count']==replay['count'] and case['base']==replay['base']
 for p,h in case['sha256'].items():assert sha(p)==h
 for name,h in replay['exact_artifact_sha256'].items():assert sha(Path(replay['reproduced_directory'])/name)==h==sha(Path(replay['original_directory'])/name)
 assert replay['original_memory_origins_sha256']==replay['reproduced_memory_origins_sha256'];origins=load(Path(replay['reproduced_directory'])/'native.sv.origins.json');assert len(origins['memories'])==case['count']
 for key in ['read_waits','write_waits','independent','wide_ids','host_stalled','blocked_reset','read_retired','write_retired','invalid_ready_samples']:assert case['coverage'][key]>0
 if case['count']==8:
  expected={'GGFASEDReadBuffer128x8_7':(1024,129),'GGFASEDReadBuffer2x1_5':(2,129),'GGFASEDReadBuffer1x8_1':(8,129)}
  shapes={m['source']['module']:(m['source']['depth'],m['source']['width']) for m in origins['memories']}
  for name,shape in expected.items():assert shapes[name]==shape
oracle=cpp/'test/Transforms/Inputs/MultiFASEDEgress';provenance=load(oracle/'provenance.json')
for p,h in provenance['source_sha256'].items():assert sha(root/p)==h
for r in provenance['oracles']:
 p=oracle/r['file'];assert sha(p)==r['sha256'] and hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==r['uncompressed_sha256']
logs={'legacy-ctest.log':['fased-response-releaser','fased-write-egress','fased-read-scheduler'],'read-buffer-ctest.log':['fased-read-buffer'],'translation-ctest.log':['fased-read-translation'],'final-focused-ctest.log':['fased-timing-cycle','fased-multi-ingress'],'final-native-ctest.log':['fased-multi-egress','fased-frfcfs-bridge'],'source-qualified-ctest.log':['multi-fased-egress-source-rtl']}
for p,names in logs.items():
 for name in names:assert re.search(r'Test\s+#\d+:\s+goldengate-'+name+r'\s+\.+\s+Passed',(w/p).read_text()),(p,name)
assert '20 combinations, 72 models, 316 exact helper replays, 9 atomic rejections passed' in (w/'unit.log').read_text()
witness=load(w/'invalid-read-witness.json');assert sha(witness['witness_log'])==witness['witness_sha256'];assert 'fire=0 readReady=0' in witness['observed_difference']
archive=load(w/'storage-archive-verification.json');assert archive['passed'] and sha(archive['journal'])==archive['journal_sha256']
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
implementation=['include/goldengate/FASEDGeometry.h','include/goldengate/FASEDReadTranslation.h']+['lib/Transforms/FASED'+n+'.cpp' for n in ['ReadBuffer','ReadScheduler','WriteEgress','ResponseReleaser','TimingCycle','FRFCFSBridge']]+['test/Transforms/FASEDMultiEgressTest.cpp','test/Transforms/FASEDMultiIngressTest.cpp','test/Transforms/FASEDReadBufferTest.cpp','test/Transforms/MultiFASEDEgressRTLTest.py','test/MultiFASED.md','CMakeLists.txt']
evidence=['compiler.json','native-test.json','build-status.json','validated/checks-results.json','regression-identity.json','production-verification.json','source-rtl-reproduction.json','invalid-read-witness.json','storage-archive-verification.json','reference-scalac.json','reference-generations.json','unit.log']+list(logs)
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'complete_regression_compiles':12,'byte_identical_products':135,'path_only_resource_lists':9,'original_target_profile_progress_probes':10,'actual_production_models_through_read_buffer_scheduler_and_write_egress':32,'latency_profile_models_through_response_releaser':16,'production_exact_helper_body_matches':112,'production_wrapper_route_matches':112,'unique_live_production_helper_paths':112,'unit_combinations':20,'unit_models':72,'unit_exact_helper_replays':316,'unit_atomic_rejections':9,'narrow_id_production_emitter_memory_case':True,'unique_focused_ctest_suites_passed':10,'source_rtl_cases':4,'source_rtl_comparison_cycles':96000,'source_rtl_actual_production_emitter':True,'source_rtl_independent_host_payload_and_timing_plan_scoreboard':True,'source_rtl_comparison_contract':rtl['comparison_contract'],'raw_invalid_read_ready_observations':sum(c['coverage']['invalid_ready_samples'] for c in rtl['cases']),'source_rtl_scope':rtl['scope'],'source_build_scope':provenance['source_scope'],'final_builder_binding':reproduction['scope'],'source_rtl_verification':{'path':reproduction['original_verification'],'sha256':reproduction['original_verification_sha256']},'production_scope':production['scope'],'remaining_boundaries':['Independent latency and DDR timing models, MMIO attachment and headers','Independent host-memory masters/address translation and ID routing','Remaining target/profile/platform matrix, Vitis, FPGA-managed streams and banked models'],'full_multiple_fased_supported':False,'full_matrix_complete':False,'implementation_sha256':{p:sha(cpp/p) for p in implementation},'evidence':{p:{'path':str(w/p),'sha256':sha(w/p)} for p in evidence},'storage_archive_restore_command':archive['restoration']};(w/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

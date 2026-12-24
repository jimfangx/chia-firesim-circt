from pathlib import Path
import datetime,gzip,hashlib,json,re
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-timing';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(w/'compiler.json');native=load(w/'native-test.json');build=load(w/'build-status.json');assert build['returncode']==0
assert sha(compiler['path'])==compiler['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-circt');assert sha(native['path'])==native['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-fased-multi-timing-test')
for p,h in build['source_sha256'].items():assert sha(cpp/p)==h,p
identity=load(w/'regression-identity.json');assert identity['passed'] and identity['compiler_sha256']==compiler['sha256'] and identity['complete_compiles']==12 and identity['byte_identical_products']==135 and identity['relocated_resource_lists']==9
production=load(w/'production-verification-final.json');assert production['passed'] and production['compiler_sha256']==compiler['sha256'] and production['native_builder_sha256']==native['sha256'];assert production['original_target_profile_probes']==10 and production['actual_models']==32 and production['latency_timing_models']==16
assert production['latency_exact_helper_body_matches']==96 and production['latency_wrapper_route_matches']==128 and production['latency_response_feedback_paths']==32 and production['unique_live_timing_helper_paths']==96
checks=load(w/'validated/checks-results.json');assert len(checks)==22 and sum(d['returncode']==0 for d in checks)==12
for d in checks:
 assert d['compiler_sha256']==compiler['sha256']
 if d['kind']=='progress':
  dram=d['settings']['memory'].startswith(('FCFS','FRFCFS'));expected='multiple FASED DRAM timing pipelines are unsupported' if dram else 'multiple FASED request-limit MMIO attachments are unsupported';assert d['returncode']==1 and expected in d['stderr_tail'] and len(d['debug_snapshots'])==(1 if dram else 2)
for r in production['rows']:
 for p,h in [(r['receipt'],r['receipt_sha256']),(r['source_receipt'],r['source_receipt_sha256']),(r['snapshot'],r['snapshot_sha256']),(r['report'],r['report_sha256'])]:assert sha(p)==h
 assert sha(r['command'][0])==r['tool_sha256']
 if r['through_latency_timing']:assert r['tool_sha256']==native['sha256'] and load(r['report'])['unique_live_helper_paths']==6*r['models']
reproduction=load(w/'source-rtl-reproduction.json');assert reproduction['passed'] and reproduction['final_builder_sha256']==native['sha256'] and reproduction['comparison_cycles_bound_to_final_builder']==96000
rtl=load(reproduction['original_verification']);assert sha(reproduction['original_verification'])==reproduction['original_verification_sha256'];assert rtl['passed'] and rtl['native_test_sha256']==reproduction['original_builder_sha256'] and rtl['native_rtl_emitter'] and rtl['independent_request_order_pairing_and_deadline_scoreboard'] and len(rtl['cases'])==4 and rtl['comparison_cycles']==96000
for case,replay in zip(rtl['cases'],reproduction['cases']):
 assert case['count']==replay['count'] and case['base']==replay['base']
 for p,h in case['sha256'].items():assert sha(p)==h
 for name,h in replay['exact_artifact_sha256'].items():assert sha(Path(replay['reproduced_directory'])/name)==h==sha(Path(replay['original_directory'])/name)
 assert replay['original_memory_origins_sha256']==replay['reproduced_memory_origins_sha256']
 for key in ['independent','blocked_reset','wide_ids','read_retired','write_retired','aw_ahead','w_ahead','read_blocked','write_blocked','zero_limits','lowered_limits','zero_latencies','large_latencies']:assert case['coverage'][key]>0
oracle=cpp/'test/Transforms/Inputs/MultiFASEDTiming';provenance=load(oracle/'provenance.json');assert load(w/'reference-scalac.json')['returncode']==0
for p,h in {**provenance['source_sha256'],**provenance['dependency_sha256']}.items():assert sha(root/p)==h
for row in provenance['oracles']:
 p=oracle/row['file'];assert sha(p)==row['sha256'] and hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==row['uncompressed_sha256']
focused=['timing-cycle','read-latency','write-latency','timing-aw-queue','write-pairing','write-retirement','write-admission','read-admission','request-limits','multi-timing','multi-egress','multi-ingress']
for name in focused:assert re.search(r'Test\s+#\d+:\s+goldengate-fased-'+name+r'\s+\.+\s+Passed',(w/'focused-ctest.log').read_text()),name
for log,name in [('final-native-ctest.log','fased-multi-timing'),('source-ctest.log','multi-fased-timing-source-rtl')]:assert re.search(r'Test\s+#\d+:\s+goldengate-'+name+r'\s+\.+\s+Passed',(w/log).read_text())
assert '20 combinations, 72 models, 432 exact helper replays, 12 atomic rejections passed' in (w/'unit-final.log').read_text()
archive=load(w/'storage-archive-verification.json');archive_command=load(w/'storage-archive-command.json');assert archive['journal']==archive_command[archive_command.index('--journal')+1];assert archive['passed'] and sha(archive['journal'])==archive['journal_sha256'];assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
implementation=['include/goldengate/FASEDModelStage.h']+['lib/Transforms/FASED'+n+'.cpp' for n in ['TimingCycle','ReadLatency','WriteLatency','TimingAWQueue','WritePairing','WriteRetirement','WriteAdmission','ReadAdmission','RequestLimits']]+['test/Transforms/FASEDMultiTimingTest.cpp','test/Transforms/MultiFASEDTimingRTLTest.py','test/Transforms/FASEDMultiEgressTest.cpp','test/Transforms/FASEDTimingCycleTest.cpp','test/Transforms/FASEDWriteLatencyTest.cpp','test/MultiFASED.md','CMakeLists.txt']
evidence=['compiler.json','native-test.json','build-status.json','regression-identity.json','production-verification-final.json','validated/checks-results.json','reference-scalac.json','reference-generations.json','source-rtl-reproduction.json','focused-ctest.log','unit-final.log','final-native-ctest.log','source-ctest.log','storage-archive-verification.json']
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'complete_regression_compiles':12,'byte_identical_products':135,'path_only_resource_lists':9,'unit_combinations':20,'unit_models':72,'unit_exact_helper_replays':432,'unit_atomic_rejections':12,'unique_focused_ctest_suites_passed':13,'source_rtl_cases':4,'source_rtl_comparison_cycles':96000,'source_rtl_comparison_contract':rtl['comparison_contract'],'source_rtl_scope':rtl['scope'],'source_build_scope':provenance['source_scope'],'final_builder_binding':reproduction['scope'],'original_target_profile_probes':10,'actual_production_models':32,'latency_timing_models':16,'latency_exact_helper_body_matches':96,'latency_wrapper_route_matches':128,'latency_response_feedback_paths':32,'latency_unique_live_helper_paths':96,'production_scope':production['scope'],'full_multiple_fased_supported':False,'full_matrix_complete':False,'remaining_boundaries':['Independent DDR timing and functional attachment','Per-model request-limit/latency/statistics MMIO attachment and headers','Independent host-memory masters/address translation and ID routing','Remaining eligible target/profile/platform matrix and inventory expansion, Vitis, FPGA-managed streams and banked LLC'],'implementation_sha256':{p:sha(cpp/p) for p in implementation},'evidence':{p:{'path':str(w/p),'sha256':sha(w/p)} for p in evidence},'storage_archive_restore_command':archive['restoration']};(w/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

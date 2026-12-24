from pathlib import Path
import collections,datetime,gzip,hashlib,json,re,sys
root=Path.cwd();work=root/'.local/config-matrix/multi-tsi'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(work/'compiler.json');assert sha(compiler['path'])==compiler['sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-circt')
rows=[load(p) for p in (work/'initial-native/rows').glob('*/result.json') if load(p)['target'] in ['chipyard.MultiTSI2RocketConfig','chipyard.MultiTSI4RocketConfig']]
expected={(f'chipyard.MultiTSI{n}RocketConfig',board,memory) for n in [2,4] for board in ['u200','u250','u280','vcu118','f1','f2','corigin','v80','nitefury'] for memory in ['', 'FRFCFS64GBQuadRankLLC4MB']}
assert len(rows)==36 and {(d['target'],d['platform'],d['settings']['memory']) for d in rows}==expected
assert all(d['status']=='compiled' and d['compiler_sha256']==compiler['sha256'] for d in rows)
features=load(work/'feature-probe-results.json');assert len(features)==8 and all(d['returncode']==0 and d['compiler_sha256']==compiler['sha256'] for d in features)
production=load(work/'production-verification.json');wiring=load(work/'response-wiring-verification.json');identity=load(work/'regression-identity.json')
assert production['passed'] and production['selected_runs_complete'] and production['verified_rows']==44
assert wiring['passed'] and wiring['actual_tsi_response_paths']==132 and wiring['production_verification_sha256']==sha(work/'production-verification.json')
assert identity['passed'] and identity['complete_compiles']==8 and identity['byte_identical_products']==89 and identity['relocated_resource_lists']==5
assert production['compiler_sha256']==identity['compiler_sha256']==compiler['sha256']
assert sum(r['actual_decoder_replay_cases'] for r in production['rows'])==1452
for r in production['rows']:
 p=Path(r['receipt']);assert sha(p)==r['receipt_sha256'];d=load(p)
 for n,h in d['products'].items():assert sha(p.parent/'candidate'/n)==h
 assert sha(r['source_receipt'])==r['source_receipt_sha256']
checks=load(work/'checks-results.json');assert len(checks)==12
chiplets=[r for r in checks if r['kind']=='chiplets'];before=[r for r in checks if r['kind']=='before']
assert len(chiplets)==len(before)==2
assert all(r['returncode']==1 and 'multiple FASED constructors are unsupported' in r['stderr_tail'] for r in chiplets)
assert all(r['returncode']==1 and 'multiple TSI constructors are unsupported' in r['stderr_tail'] for r in before)
rtl_path=root/'.local/goldengate-circt-tests/multi-tsi-source-rtl/verification.json';rtl=load(rtl_path)
assert rtl['passed'] and rtl['comparison_cycles']==72000 and rtl['host_cycles']==72003
assert rtl['native_test_sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-tsi-multi-test')
for r in rtl['runs']:
 for p,h in r['sha256'].items():assert sha(p)==h
 for n in ['fifo_full','independent_fires','target_resets','stalled_resets','zero_strobe_writes']:assert r['coverage'][n]>0
oracle=root/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/MultiTSI';provenance=load(oracle/'provenance.json')
for p,h in provenance['source_sha256'].items():assert sha(root/p)==h
for r in provenance['oracles']:
 assert sha(oracle/r['file'])==r['sha256'];assert hashlib.sha256(gzip.decompress((oracle/r['file']).read_bytes())).hexdigest()==r['uncompressed_sha256']
logs={'initial-ctest.log':['tsi-header','tsi-mmio','tsi-word-queues','tsi-multi','tsi-token'],'control-tests.log':['simulation-master-control','control-address-decode'],'multi-header-ctest.log':['tsi-multi-header']}
for p,names in logs.items():
 for n in names:assert re.search(r'Test\s+#\d+:\s+goldengate-'+n+r'\s+\.+\s+Passed',(work/p).read_text())
debug=load(work/'selected-debug-results.json');assert len(debug)==2
for r in debug:
 assert len(r['debug_snapshots'])==7
 for n,h in r['debug_snapshots'].items():assert sha(work/'selected-debug'/r['name']/'candidate'/n)==h
 if r['returncode']==0:
  ref=Path(r['source_receipt']);old=load(ref)
  for n,h in r['products'].items():
   p=work/'selected-debug'/r['name']/'candidate'/n;q=ref.parent/'candidate'/n;assert sha(p)==h
   if h==old['products'][n]:continue
   assert n=='firrtl_black_box_resource_files.f'
   def resources(p):return [(Path(x).name,sha(x)) for x in p.read_text().splitlines() if x.strip()]
   assert resources(p)==resources(q)
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
overlay=load(work/'frontend-overlay.json');assert overlay['unchanged_entries_verified']==56457 and len(overlay['class_sha256'])==5
assert sha(overlay['frontend'])==overlay['frontend_sha256']
cpp=root/'sims/firesim/sim/goldengate-circt'
implementation=['include/goldengate/TSITokenEngine.h','lib/Transforms/TSITokenEngine.cpp','lib/Transforms/TSIWordQueues.cpp','lib/Transforms/TSIMMIOBank.cpp','lib/Transforms/ClockBridgeControl.cpp','lib/Transforms/SimulationMasterControl.cpp','lib/Transforms/ControlAddressDecode.cpp','lib/Transforms/PrintBridgeMMIO.cpp','lib/Support/TSIHeader.cpp','tools/goldengate.cpp','CMakeLists.txt','test/Transforms/TSIMultiTest.cpp','test/Transforms/MultiTSIRTLTest.py','test/Support/TSIMultiHeaderTest.cpp']
evidence=['compiler.json','production-verification.json','response-wiring-verification.json','regression-identity.json','checks-results.json','feature-probe-results.json','selected-debug-results.json','frontend-overlay.json','frontend-scalac.json','reference-scalac.json','reference-generations.json']+list(logs)
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'selected_named_matrix_compiles':36,'active_instrumentation_compiles':8,'complete_production_regression_compiles':8,'additional_selective_debug_compile':1,'successful_selected_current_compiles':53,'unique_focused_ctest_suites_passed':8,'source_native_rtl_cases':3,'source_native_rtl_comparison_cycles':72000,'source_native_rtl_host_cycles':72003,'production_headers_and_geometry_checked':44,'independent_tsi_instances_and_response_paths_checked':132,'production_decoder_address_cases':1452,'actual_aw_ar_decoder_comparisons':2904,'byte_identical_regression_products':89,'regression_resource_lists_with_path_only_changes':5,'prior_compiler_reproduced_multiple_tsi_rejections':2,'original_chiplet_targets_advance_to_multiple_fased_gate':2,'header_memory_modes_checked':['distinct named regions and opposite signed offsets','shared named region','None alongside named-memory bridge','all None without a LoadMem header'],'multi_header_late_atomic_rejections':4,'multi_token_atomic_rejections':5,'native_counts_checked':[1,2,3,4,8],'source_reference_build':'Isolated cached Scala/Chisel compilation of complete original widget sources; not a full SBT assembly.','supplemental_frontend_scope':'Five supplemental target classes added; 56457 prior entries unchanged. Original firechip.jar unchanged.','full_multiple_tsi_supported':True,'full_multiple_fased_supported':False,'full_matrix_complete':False,'remaining_boundaries':['Independent multiple FASED engines and host-memory master routing','Remaining target/profile/platform inventory and unresolved source failures','Vitis, FPGA-managed streams, banked LLC and other unimplemented profile combinations'],'source_native_verification':{'path':str(rtl_path),'sha256':sha(rtl_path)},'implementation_sha256':{p:sha(cpp/p) for p in implementation},'evidence':{p:{'path':str(work/p),'sha256':sha(work/p)} for p in evidence}}
(work/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

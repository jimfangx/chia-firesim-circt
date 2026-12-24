from pathlib import Path
import datetime,hashlib,json,re
root=Path.cwd();work=root/'.local/config-matrix/fased-multi-control'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
current=load(work/'typed-validation-current/native-verification.json');identity=load(work/'typed-validation-current/regression-identity.json');production=load(work/'production-verification.json');rtl=load(work/'decoder-rtl-verification.json');retained=load(work/'native-verification.json')
compiler=root/'.local/goldengate-circt-tests/goldengate-circt';h=sha(compiler);builder=root/'.local/goldengate-circt-tests/goldengate-fased-control-banks-test'
assert current['passed'] and identity['passed'] and current['compiler_sha256']==identity['compiler_sha256']==h
assert current['successful_production_regressions']==identity['complete_compiles']==8 and identity['byte_identical_products']==89 and identity['relocated_resource_lists']==5
assert len(current['blocked_probes_advancing_beyond_per_model_control_allocation'])==7
assert production['passed'] and production['original_target_profile_platform_probes']==7 and production['independent_model_banks']==24 and production['actual_materialized_register_rows']==840 and production['current_bank_module_exact_matches']==104
assert production['current_builder_binary_sha256']==sha(builder)
assert retained['passed'] and retained['successful_production_regressions']==8 and len(retained['blocked_probes_advancing_beyond_per_model_control_allocation'])==7
assert rtl['passed'] and rtl['production_decoder_cases']==7 and rtl['compiler_sha256']==production['compiler_sha256']==retained['compiler_sha256']
for row in production['rows']:
 for p,hx in [(row['bank_snapshot'],row['bank_snapshot_sha256']),(row['decoder_snapshot'],row['decoder_snapshot_sha256']),(row['current_bank_ir'],row['current_bank_ir_sha256'])]:assert sha(p)==hx
 assert row['current_builder_sha256']==sha(builder)
for row in rtl['runs']:
 assert sha(row['source_snapshot'])==row['source_snapshot_sha256']
 for p,hx in row['artifacts'].items():assert sha(p)==hx
 for p in production['rows']:
  if p['decoder_snapshot']==row['source_snapshot']:assert p['decoder_snapshot_sha256']==row['source_snapshot_sha256'];break
 else:raise AssertionError('RTL decoder lacks matching production bank proof')
logs={'goldengate-fased-control-banks':'control-banks-final-ctest.log','goldengate-control-address-decode':'focused-typed-ctest.log','goldengate-fased-header':'focused-typed-ctest.log'}
for name,p in logs.items():assert re.search(r'Test\s+#\d+:\s+'+name+r'\s+\.+\s+Passed',(work/p).read_text())
assert '56 profiles/counts, 210 independent models, 12 atomic rejections passed' in (work/'control-banks-final-verbose.log').read_text()
assert 'Ran 15 tests' in (work/'python-tests.log').read_text() and (work/'python-tests.log').read_text().rstrip().endswith('OK')
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
source_files=['include/goldengate/FASEDControlBanks.h','lib/Transforms/FASEDControlBanks.cpp','lib/Transforms/ControlAddressDecode.cpp','tools/goldengate.cpp','test/Transforms/FASEDControlBanksTest.cpp','CMakeLists.txt']
evidence=['typed-validation-current/native-verification.json','typed-validation-current/native-results.json','typed-validation-current/regression-identity.json','native-verification.json','production-verification.json','decoder-rtl-verification.json','focused-typed-ctest.log','control-banks-final-ctest.log','control-banks-final-verbose.log','python-tests.log','build-typed-validation.log','build-production-export.log']
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'current_compiler':str(compiler),'current_compiler_sha256':h,'current_bank_builder_sha256':sha(builder),'selected_current_complete_regression_compiles':8,'current_identical_products':89,'current_resource_lists_with_path_only_changes':5,'current_original_target_profile_probes_passing_control_allocation':7,'unit_profile_count_combinations':56,'unit_model_bank_sets':210,'unit_atomic_rejection_cases':12,'unique_focused_ctest_suites_passed':3,'python_tests_passed':15,'retained_production_probe_cases':7,'retained_production_model_bank_sets':24,'materialized_register_rows_verified':840,'current_builder_modules_matching_retained_production_IR':104,'production_decoder_rtl_cases':7,'actual_aw_ar_decoder_comparisons':rtl['actual_aw_ar_comparisons'],'retained_IR_and_decoder_compiler_sha256':production['compiler_sha256'],
 'epoch_scope':'The ec08bd9f compiler produced the retained production IR and actual decoder RTL. The latest a816d4f0 compiler adds capacity/profile validation before bank construction. All 104 latest builder module definitions match the retained production bank IR exactly for the original constructors. Eight complete regressions and seven blocked-target probes were rerun with the latest compiler. Repeated epochs are not counted as new target/profile/platform coverage.',
 'scope':'Independent constructor-ordered FASED register definitions and MMIO regions, atomic multi-bank staging, per-model constructor/geometry/default preservation, complete existing-production byte identity and actual decoder RTL. Seven original-target probes still fail explicitly at multiple FASED token engines or multiple TSI bridges; none is credited as a complete compile success.',
 'remaining_boundaries':current['blocked_probes_advancing_beyond_per_model_control_allocation'],'implementation_sha256':{p:sha(root/'sims/firesim/sim/goldengate-circt'/p) for p in source_files},'evidence':{p:{'path':str(work/p),'sha256':sha(work/p)} for p in evidence},'full_multiple_fased_supported':False,'full_multiple_tsi_supported':False,'full_matrix_complete':False}
(work/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence','remaining_boundaries']},indent=2))

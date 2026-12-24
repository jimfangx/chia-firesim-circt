from pathlib import Path
import datetime,json,re,sys
root=Path.cwd();sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/memory-regions'
sha=matrix.digest
native=json.loads((work/'native-verification.json').read_text());assert native['passed']
compiler=json.loads((work/'compiler.json').read_text());assert sha(compiler['path'])==compiler['sha256']==native['compiler_sha256']
source=json.loads((work/'reference-scalac.json').read_text());runtime=json.loads((work/'reference-run.json').read_text());assert source['returncode']==runtime['returncode']==0
for p,h in source['source_sha256'].items():assert sha(root/p)==h
frozen=root/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/HostMemoryAllocation'
provenance=json.loads((frozen/'provenance.json').read_text());assert sha(frozen/'oracle.json')==provenance['oracle_sha256']==sha(work/'oracle.json')
for p,h in provenance['classpath_sha256'].items():assert sha(p)==h
rows=json.loads((frozen/'oracle.json').read_text());assert len(rows)==56 and sum(r['passed'] for r in rows)==37
assert all('exceeds host capacity' in r['error'] for r in rows if not r['passed'])
log=(work/'focused-ctest.log').read_text();tests=['goldengate-fased-address-translation','goldengate-host-memory-allocation','goldengate-loadmem-requests']
for name in tests:assert re.search(r'Test\s+#\d+:\s+'+name+r'\s+\.+\s+Passed',log)
assert 'Ran 15 tests' in (work/'python-tests.log').read_text() and (work/'python-tests.log').read_text().rstrip().endswith('OK')
files=['reference-scalac.json','reference-run.json','focused-ctest.log','python-tests.log','native-results.json','native-verification.json','build-compiler.log','production-memory-constructors.json']
sources=['include/goldengate/HostMemoryAllocation.h','include/goldengate/HostMemoryGeometry.h','test/Transforms/HostMemoryAllocationTest.cpp','CMakeLists.txt']
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler':compiler,'actual_FPGATop_source_cases':56,'source_allocation_accepts':37,'source_capacity_rejections':19,'additional_malformed_input_atomicity_checks':19,'unique_focused_ctest_suites_passed':len(tests),'python_tests_passed':15,'successful_production_regressions':native['successful_production_regressions'],'byte_identical_products':native['identical_products'],'relocated_resource_lists':native['relocated_resource_lists'],'original_targets_passing_allocation_then_rejecting_at_remaining_boundary':native['blocked_targets_advancing_beyond_allocation'],
 'implementation_sha256':{p:sha(root/'sims/firesim/sim/goldengate-circt'/p) for p in sources},'evidence':{p:{'path':str(work/p),'sha256':sha(work/p)} for p in files},'frozen_oracle_sha256':sha(frozen/'oracle.json'),'scope':'Memory grouping by name, union span including holes, unrounded-size/UTF-16-name sorting, page rounding, sequential placement and offsets match the real Scala FPGATop constructor. LoadMem receives the aggregate allocation. Existing zero/single-model products remain identical apart from resource-list paths. Multiple FASED engines and TSI bridges remain unsupported. No new RTL-cycle or FPGA validation claim is made.','native_progress_harness_note':'All twelve compiler invocations terminated. The first harness expected a later multiple-FASED/TSI diagnostic and returned 1 after recording the four real request-limit failures. The corrected verifier checks that exact earlier unsupported boundary without rerunning or counting those failures as successful compiles.','initial_regression_repaired':'The initial allocator assumed every annotation had widgetClass and crashed in two legacy suites. The attribute is now checked before comparison, mixed-annotation coverage is present, and all three rebuilt suites pass.','full_multiple_fased_supported':False,'full_matrix_complete':False}
(work/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

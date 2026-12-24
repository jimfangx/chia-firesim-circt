from pathlib import Path
import collections, datetime, hashlib, itertools, json, re
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'multi-uart'
def load(p): return json.loads(Path(p).read_text())
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()
compiler = root / '.local/goldengate-circt-tests/goldengate-circt'; compiler_sha=sha(compiler)
platforms=['u200','u250','u280','vcu118','f1','f2','corigin','v80','nitefury']
targets=['chipyard.MultiUART2RocketConfig','chipyard.MultiUART4RocketConfig']
named=[load(p) for p in (base/'multi-uart-native/rows').glob('*/result.json')]
assert len(named)==36 and all(d['status']=='compiled' and d['compiler_sha256']==compiler_sha for d in named)
assert {(d['target'],d['platform'],d['settings']['memory']) for d in named}==set(itertools.product(targets,platforms,['','FRFCFS64GBQuadRankLLC4MB']))
ordinary=load(work/'instrumented-results.json'); explicit=load(work/'feature-probe-results.json'); regressions=load(work/'regression-results.json'); no_uart=load(work/'feature-probe-no-uart-results.json')
assert len(ordinary)==12 and len(explicit)==8 and len(regressions)==8 and len(no_uart)==4
assert all(d['returncode']==0 and d['compiler_sha256']==compiler_sha for d in ordinary+explicit+regressions+no_uart)
production=load(work/'production-verification.json');identity=load(work/'regression-identity.json')
assert production['passed'] and production['selected_runs_complete'] and production['verified_rows']==60 and production['compiler_sha256']==compiler_sha
active=[r for r in production['rows'] if r.get('instrumentation') and r['instrumentation']['active_feature_probes']]
assert len(active)==12
assert sum(r['actual_decoder_replay_cases'] for r in production['rows'])==1344
assert identity['passed'] and identity['pairs']==8
responses=load(work/'response-wiring-verification.json')
assert responses['passed'] and responses['actual_uart_response_paths']==168
assert responses['production_verification_sha256']==sha(work/'production-verification.json')
rtlpath=root/'.local/goldengate-circt-tests/multi-uart-source-rtl/verification.json';rtl=load(rtlpath)
assert rtl['passed'] and rtl['host_cycles']==72003 and rtl['comparison_cycles']==72000 and {r['count'] for r in rtl['runs']}=={2,4,8}
assert rtl['native_test_sha256']==sha(root/'.local/goldengate-circt-tests/goldengate-uart-multi-test')
for row in rtl['runs']:
    for p,h in row['sha256'].items(): assert sha(p)==h
    assert row['coverage']['fifo_stalls']>=10 and row['coverage']['independent_fires']>=10
tests={}
selected={
 'uart-tests.log':['goldengate-uart-header','goldengate-uart-serial','goldengate-uart-byte-queues','goldengate-uart-mmio'],
 'multi-tests.final.log':['goldengate-uart-multi'],
 'rtl-cycle-accounting.log':['goldengate-multi-uart-source-rtl'],
 'control-regression-tests.log':['goldengate-control-widget-writes','goldengate-clock-bridge-control','goldengate-control-address-decode'],
 'print-regression-tests.log':['goldengate-print-binding','goldengate-print-f2-control','goldengate-print-nested-cpu-allocation','goldengate-print-axi']}
for name,names in selected.items():
    p=work/name; text=p.read_text()
    for test in names:
        assert re.search(r'Test\s+#\d+:\s+'+re.escape(test)+r'\s+\.+\s+Passed',text),test
        tests[test]={'log':str(p),'sha256':sha(p)}
assert len(tests)==13
before=[load(p) for p in (work/'before-native/rows').glob('*/result.json')]
assert len(before)==2 and all(d['status']=='compile_failed' and 'multiple UARTBridgeModule constructors are unsupported' in d['stderr_tail'] for d in before)
partial=load(work/'multichip-progress/results.json')
assert len(partial)==2 and all(d['returncode']!=0 and 'LoadMem requires one supported FASED region allocation' in d['stderr_tail'] for d in partial)
sources=load(work/'reference-scalac.json');assert sources['returncode']==0
for p,h in sources['source_sha256'].items():assert sha(root/p)==h
assert all(d['returncode']==0 for d in load(work/'reference-generations.json'))
overlay=load(work/'frontend-overlay.json');assert overlay['unchanged_entries_verified']==56455 and len(overlay['class_sha256'])==2
assert sha(overlay['frontend'])==overlay['frontend_sha256']
proofs=['production-verification.json','response-wiring-verification.json','regression-identity.json','reference-scalac.json','reference-generations.json',
        'frontend-overlay.json','frontend-scalac.json','instrumented-results.json','feature-probe-results.json','feature-probe-no-uart-results.json','regression-results.json']
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'compiler':str(compiler),'compiler_sha256':compiler_sha,'selected_target_variants':targets,'selected_platforms':platforms,
 'new_named_platform_profile_compiles':36,'ordinary_profile_setting_compiles':12,'active_instrumentation_probe_compiles':8,'active_instrumentation_without_uart_compiles':4,
 'zero_single_uart_regression_compiles':8,'successful_selected_current_compiles':68,
 'actual_production_headers_baud_divisors_geometry_and_constructor_preservation_verified':60,
 'actual_global_decoder_address_replay_cases':1344,'actual_uart_response_paths_verified':168,'source_native_rtl_cases':3,'source_native_rtl_host_cycles':72003,'source_native_rtl_comparison_cycles':72000,
 'source_native_rtl_uart_counts':[2,4,8],'unique_focused_ctest_suites_passed':13,'tests':tests,
 'source_native_rtl_proof':{'path':str(rtlpath),'sha256':sha(rtlpath)},
 'regression_identical_products':identity['identical_products'],'regression_relocated_resource_lists':identity['relocated_resource_lists'],
 'pre_fix_source_preserving_failures_reproduced':2,'original_multichip_targets_advancing_to_separate_memory_gap':2,
 'ordinary_counter_scope':'The 12 ordinary Rocket profile cases contain only cover-generated counter events, disabled by source defaults. They do not establish active counter behavior. Eight additional explicit-probe cases and four UART-disabled cases exercise actual AutoCounter domains and counter printf events with two printf bridges.',
 'source_build_scope':'Isolated original Scala UART/Widget/MCRFile source rebuild and isolated supplemental target Config classes. A full SBT assembly rebuild is not claimed.',
 'initial_failures_repaired':['Static helper namespace qualification during the initial build','MLIR type syntax in the new unit fixture. The later multi-UART unit and source RTL tests pass.'],
 'evidence':{n:{'path':str(work/n),'sha256':sha(work/n)} for n in proofs},
 'full_matrix_complete':False,'scope':'Selected native multi-UART transformations, original clock/memory/constructor preservation, source RTL, driver headers and actual decoder routing. Multiple FASED regions, multiple TSI bridges, banked LLC, FPGA-managed streams, full target/platform coverage and inventory expansion remain open. No FPGA execution or timing closure is claimed.'}
(work/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:v for k,v in record.items() if k not in ['evidence','tests']},indent=2))

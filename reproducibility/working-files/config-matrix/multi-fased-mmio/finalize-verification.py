from pathlib import Path
import datetime, gzip, hashlib, json, time

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-mmio'
cpp = root / 'sims/firesim/sim/goldengate-circt'

def load(p):
    return json.loads(Path(p).read_text())

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()

required = ['production-verification-final.json', 'regression-identity.json',
            'validated/checks-results.json', 'storage-archive-v2-verification.json', 'fir-archive-verification.json']
while not all((work / n).exists() for n in required):
    time.sleep(2)
compiler = load(work / 'compiler.json')
native = load(work / 'native-test.json')
for tool in [compiler, native]:
    assert sha(tool['path']) == tool['sha256']
build = load(work / 'build-status.json')
assert build['returncode'] == 0
for n, h in build['source_sha256'].items():
    assert sha(cpp / n) == h, n
unit = load(work / 'unit-verification.json')
assert unit['passed'] and unit['returncode'] == 0
assert unit['native_builder_sha256'] == native['sha256']
assert sha(unit['log']) == unit['log_sha256']
assert (unit['combinations'], unit['models'], unit['exact_helper_replays_per_add_attach_path'], unit['atomic_rejections']) == (20,72,504,39)
focused = (work / 'focused-ctest.log').read_text()
assert '100% tests passed out of 12' in focused
assert '100% tests passed out of 1' in (work / 'source-ctest.log').read_text()
rtl_path = root / '.local/goldengate-circt-tests/multi-fased-mmio-source-rtl/verification.json'
rtl = load(rtl_path)
assert rtl['passed'] and rtl['comparison_cycles'] == 96000 and len(rtl['cases']) == 4
assert rtl['native_test_sha256'] == native['sha256']
for case in rtl['cases']:
    assert case['passed'] and case['comparison_cycles'] == 24000
    assert all(v > 0 for v in case['coverage'].values())
    for n, h in case['sha256'].items():
        assert sha(n) == h, n
provenance_path = cpp / 'test/Transforms/Inputs/MultiFASEDMMIO/provenance.json'
provenance = load(provenance_path)
for key in ['source_sha256', 'dependency_sha256']:
    for n, h in provenance[key].items():
        assert sha(root / n) == h, n
for oracle in provenance['oracles']:
    path = provenance_path.parent / oracle['file']
    assert sha(path) == oracle['sha256']
    assert hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == oracle['uncompressed_sha256']
assert load(work / 'reference-scalac.json')['returncode'] == 0
assert all(r['returncode'] == 0 for r in load(work / 'reference-generations.json'))
reg = load(work / 'regression-identity.json')
assert reg['passed'] and reg['compiler_sha256'] == compiler['sha256']
assert (reg['complete_compiles'], reg['byte_identical_products'], reg['relocated_resource_lists']) == (12,135,9)
prod = load(work / 'production-verification-final.json')
assert prod['passed'] and prod['compiler_sha256'] == compiler['sha256']
assert prod['native_builder_sha256'] == native['sha256']
assert (prod['original_target_profile_probes'],prod['actual_models'],prod['latency_mmio_models']) == (10,32,16)
assert (prod['latency_exact_helper_body_matches'],prod['latency_wrapper_route_matches'],prod['latency_statistics_feedback_paths'],prod['unique_live_mmio_helper_paths']) == (112,144,16,112)
for archive_name in ['storage-archive-verification.json','storage-archive-v2-verification.json','fir-archive-verification.json']:
    archive = load(work / archive_name)
    assert archive['passed'] and sha(archive['journal']) == archive['journal_sha256']
assert sha(root / '.classpath_cache/firechip.jar') == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
names = ['compiler.json','native-test.json','build-status.json','build-validation-notes.json',
         'unit-verification.json','debug-unit.log','focused-ctest.log','source-ctest.log',
         'regression-identity.json','production-verification-final.json','validated/checks-results.json',
         'reference-scalac.json','reference-generations.json','named-source-cache-reuse.json',
         'storage-archive-verification.json','storage-archive-v2-verification.json','fir-archive-verification.json','fir-archive-roundtrip.json']
evidence = {n:{'path':str(work/n),'sha256':sha(work/n)} for n in names}
for name, path in [('source_rtl',rtl_path),('reference_provenance',provenance_path)]:
    evidence[name] = {'path':str(path),'sha256':sha(path)}
implementation = dict(build['source_sha256'])
for name in ['CMakeLists.txt','test/MultiFASED.md','test/Transforms/MultiFASEDMMIORTLTest.py']:
    implementation[name] = sha(cpp / name)
record = {
    'passed':True, 'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'compiler_sha256':compiler['sha256'], 'native_builder_sha256':native['sha256'],
    'complete_regression_compiles':12, 'byte_identical_products':135, 'path_only_resource_lists':9,
    'unit_combinations':20, 'unit_models':72, 'unit_exact_helper_replays_per_add_attach_path':504,
    'unit_add_attach_paths':2, 'unit_atomic_rejections':39,
    'unique_focused_suites_passed':14, 'focused_ctest_suites_passed':13,
    'native_unit_execution':'Identical registered CTest argv executed directly with diagnostic tracing enabled; terminal return code zero. Twelve legacy CTests and the source RTL CTest passed separately.',
    'source_rtl_cases':4, 'source_rtl_comparison_cycles':96000,
    'source_rtl_comparison_contract':rtl['comparison_contract'], 'source_rtl_scope':rtl['scope'],
    'source_build_scope':provenance['source_scope'],
    'final_builder_binding':'All four source comparisons directly used the final native builder SHA; no reproduction or extra cycles credited.',
    'original_target_profile_probes':10, 'actual_production_models':32, 'latency_mmio_models':16,
    'latency_exact_helper_body_matches':112, 'latency_wrapper_route_matches':144,
    'latency_statistics_feedback_paths':16, 'latency_unique_live_helper_paths':112,
    'production_scope':prod['scope'], 'full_multiple_fased_supported':False, 'full_matrix_complete':False,
    'remaining_boundaries':['Independent DDR timing attachment','Independent host-memory masters, address translation and ID routing','Per-model generated driver headers','Remaining eligible matrix, inventory expansion, Vitis, FPGA-managed streams, banked LLC and LBP32+LLC'],
    'implementation_sha256':implementation, 'evidence':evidence
}
(work / 'verification.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

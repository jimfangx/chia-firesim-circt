from pathlib import Path
import collections, datetime, hashlib, itertools, json
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'ddr-organizations'
def load(p): return json.loads(Path(p).read_text())
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()
compiler = root / '.local/goldengate-circt-tests/goldengate-circt'; compiler_sha = sha(compiler)
profiles = ['FCFS8GBQuadRank', 'FCFS8GBQuadRankLLC4MB', 'FRFCFS8GBQuadRank',
            'FRFCFS8GBQuadRankLLC4MB', 'FRFCFS64GBQuadRank', 'FRFCFS64GBQuadRankLLC4MB']
platforms = ['u200', 'u250', 'u280', 'vcu118', 'f1', 'f2', 'corigin', 'v80', 'nitefury']
targets = ['chipyard.RocketConfig', 'chipyard.TraceGenConfig']
named = [load(p) for p in (base / 'ddr-organizations-native/rows').glob('*/result.json')]
assert len(named) == 108 and all(d['status'] == 'compiled' and d['compiler_sha256'] == compiler_sha for d in named)
assert {(d['target'], d['platform'], d['settings']['memory']) for d in named} == set(itertools.product(targets, platforms, profiles))
regressions = [load(p) for p in (base / 'ddr-organizations-regressions/rows').glob('*/result.json')]
assert len(regressions) == 16 and all(d['status'] == 'compiled' and d['compiler_sha256'] == compiler_sha for d in regressions)
assert {(d['platform'], d['settings']['memory']) for d in regressions} == set(itertools.product(
    ['u250', 'f2', 'nitefury', 'corigin'], ['', 'LBP32R32W', 'FCFS16GBQuadRankLLC4MB', 'FRFCFS16GBQuadRankLLC4MB']))
supplemental = load(work / 'supplemental-results.json')
assert len(supplemental) == 24 and all(d['compiler_sha256'] == compiler_sha for d in supplemental)
assert sum(d['returncode'] == 0 for d in supplemental) == 22
production = load(work / 'production-verification.json'); identity = load(work / 'identity-verification.json')
assert production['passed'] and production['selected_runs_complete'] and production['compiler_sha256'] == compiler_sha
assert production['verified_rows'] == 130 and len(production['expected_capacity_rejections']) == 2
assert identity['passed'] and identity['selected_identity_checks_complete']
assert identity['other_platform_regression_pairs'] == 16 and identity['equivalent_setting_pairs'] == 6
assert all(d['compiler_sha256'] == compiler_sha for d in identity['other_platform_regressions'] + identity['aliases'])
assert all(d['reference_compiler_sha256'] == compiler_sha for d in identity['aliases'])
source = load(work / 'source-native-verification.json')
assert source['passed'] and source['source_native_rtl_cases'] == 21 and source['source_native_rtl_cycles'] == 223260
for p, expected in source['native_executable_sha256'].items(): assert sha(p) == expected
for p, expected in source['test_logs'].items(): assert sha(p) == expected
for test in source['tests']:
    assert sha(test['verification']) == test['sha256']
python_tests = (work / 'python-harness-tests.log').read_text()
assert 'Ran 13 tests' in python_tests and '\nOK\n' in python_tests
assert load(work / 'upstream-source-identity.json')['passed']
assert load(work / 'configuration-check.json')['geometry']['passed']
assert load(work / 'legacy-oracle-byte-identity.json')['passed']
for proof in ['production-verification.json', 'identity-verification.json', 'source-native-verification.json']:
    assert load(work / proof)['passed']
proofs = ['production-verification.json', 'identity-verification.json', 'source-native-verification.json',
          'configuration-check.json', 'upstream-source-identity.json', 'reference-scalac.json',
          'legacy-oracle-byte-identity.json', 'testbench-completeness-identity.json']
record = {
    'passed': True, 'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'compiler': str(compiler), 'compiler_sha256': compiler_sha,
    'upstream_revision': '9db588176c19e7252ed3027b2028bc21095f863a',
    'new_profiles': profiles, 'new_nonbanked_f2_aliases': [
        'DefaultF2FRFCFS16GBQuadRankConfig', 'DefaultF2FRFCFS64GBQuadRankConfig', 'DefaultF2LLCConfig'],
    'selected_profile_platform_compiles': 108, 'selected_targets': targets, 'selected_platforms': platforms,
    'other_platform_profile_regression_compiles': 16, 'supplemental_compiles': 22,
    'explicit_alias_reference_compiles': 2, 'current_compiler_successful_compiles': 148,
    'historical_compiler_additional_comparison_compile': 1,
    'expected_128gib_capacity_rejections': 2, 'production_headers_geometry_and_source_constructors_verified': 130,
    'source_native_rtl_cases': 21, 'source_native_rtl_cycles': 223260,
    'unique_focused_ctest_suites_passed': 13, 'python_matrix_harness_tests_passed': 13,
    'regression_and_alias_comparison_pairs': 22,
    'identical_products': identity['identical_products'],
    'path_only_resource_manifests': identity['path_only_resource_manifests'],
    'regression_pairs_with_only_unused_three_bit_source_consumer_correction': sum(
        bool(x['source_consumer_only_rtl_corrections']) for x in identity['other_platform_regressions']),
    'evidence': {n: {'path': str(work / n), 'sha256': sha(work / n)} for n in proofs},
    'python_harness_test_log': {'path': str(work / 'python-harness-tests.log'), 'sha256': sha(work / 'python-harness-tests.log')},
    'full_matrix_complete': False,
    'scope': 'Selected original Rocket/TraceGen targets, DDR profiles, physical platform geometry, retained source constructors/clocks, source/native RTL and generated C++ headers. No FPGA execution or timing closure. The full target/configuration/platform objective, inventory expansion, banked LLC and FPGA-managed streams remain open.'}
(work / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({k:v for k,v in record.items() if k != 'evidence'}, indent=2))

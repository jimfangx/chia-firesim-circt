from pathlib import Path
import datetime
import hashlib
import json
import time

root = Path.cwd(); work = root / '.local/config-matrix/multi-fased-ddr'
cpp = root / 'sims/firesim/sim/goldengate-circt'
ci = root / '.local/goldengate-circt-tests/multi-fased-ddr-source-rtl'
cache = {}
def sha(path):
    path = Path(path).resolve(); stat = path.stat(); key = (path, stat.st_size, stat.st_mtime_ns)
    if key not in cache:
        h = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''): h.update(block)
        cache[key] = h.hexdigest()
    return cache[key]
def load(path): return json.loads(Path(path).read_text())
def wait_json(path):
    while True:
        try: return load(path)
        except (FileNotFoundError, json.JSONDecodeError): time.sleep(2)
def hashes(values):
    for path, digest in values.items(): assert sha(path) == digest, path
def digest_named(row, name):
    found = [h for p, h in row['sha256'].items() if p.endswith('/' + name)]
    assert len(found) == 1, (name, found)
    return found[0]

source_ctest = wait_json(work / 'source-rtl-ctest-status.json')
assert source_ctest['returncode'] == 0
assert '100% tests passed out of 1' in (work / 'source-rtl-ctest.log').read_text()
source = load(ci / 'verification.json'); assert source['passed']
assert len(source['runs']) == 4 and source['models'] == 18 and source['total_simulation_clocks'] == 96008
assert sum(r['source_outputs_checked'] for r in source['runs']) == 930
assert source['test_sha256'] == sha(cpp / 'test/Transforms/MultiFASEDDDRRTLTest.py')
assert source['provenance_sha256'] == sha(cpp / 'test/Transforms/Inputs/MultiFASEDDDR/provenance.json')
provenance = load(cpp / 'test/Transforms/Inputs/MultiFASEDDDR/provenance.json')
hashes({root / n: h for n, h in provenance['sources'].items()})

compiler = load(work / 'compiler.json'); native = load(work / 'native-test.json')
for tool in (compiler, native): assert sha(tool['path']) == tool['sha256']
assert source['native_test_sha256'] == source_ctest['tool_sha256']['goldengate-fased-frfcfs-multi-test'] == native['sha256']
assert source['rtl_emitter_sha256'] == source_ctest['tool_sha256']['goldengate-simulator-rtl-test']
emitter_build = load(work / 'emitter-build-status.json')
assert emitter_build['returncode'] == 0 and emitter_build['emitter_sha256'] == source['rtl_emitter_sha256']
hashes({root / n: h for n, h in emitter_build['source_sha256'].items()})
build = load(work / 'build-status.json'); legacy_build = load(work / 'legacy-build-status.json')
assert build['returncode'] == legacy_build['returncode'] == 0
for record in (build, legacy_build): hashes({cpp / n: h for n, h in record['source_sha256'].items()})

native_ctest = load(work / 'native-ctest-status.json')
assert native_ctest['returncode'] == 0 and native_ctest['native_sha256'] == native['sha256']
assert '32 configurations, 120 models, 1440 helper body replays, 57480 wrapper leaf routes, 32 repeats and 8 atomic negatives passed' in (work / 'native-ctest-detail.log').read_text()
legacy = load(work / 'legacy-ctest-status.json'); assert legacy['returncode'] == 0
assert '100% tests passed out of 6' in (work / 'legacy-ctest.log').read_text()

prototype = wait_json(work / 'production-rtl/verification.json')
assert prototype['passed'] and len(prototype['runs']) == 4
assert prototype['native_test_sha256'] == native['sha256'] and prototype['emitter_sha256'] == source['rtl_emitter_sha256']
prototype_rows = {r['name']: r for r in prototype['runs']}
bindings = []
for row in source['runs']:
    hashes(row['sha256'])
    previous = prototype_rows[row['name']]; hashes(previous['sha256'])
    assert row['coverage'] == previous['coverage']
    assert digest_named(row, 'native.mlir') == digest_named(previous, 'native.mlir')
    assert digest_named(row, 'tb.sv') == digest_named(previous, 'tb.sv')
    # Parsing the same MLIR at another path changes emitted source-location
    # comments. Permit only the exact input filename substitution, not arbitrary
    # comment stripping, formatting changes or hardware normalization.
    ci_input = row['commands'][1][1]
    prior_emission = next(cmd for cmd in previous['commands'] if 'rtl-emitter-' in Path(cmd[0]).name)
    old_input = prior_emission[1]
    current_rtl = ci / row['name'] / 'native.sv'
    old_rtl = work / 'production-rtl' / row['name'] / 'native.sv'
    assert current_rtl.read_text().replace(ci_input, old_input) == old_rtl.read_text(), row['name']
    bindings.append(dict(name=row['name'], same_mlir=True, same_testbench=True,
        same_rtl_except_exact_input_path=True, same_transaction_coverage=True))

attachment = load(work / 'original-attachment-verification.json')
assert attachment['passed'] and attachment['native_sha256'] == native['sha256']
assert (attachment['original_ddr_cases'], attachment['original_ddr_models'], attachment['exact_helper_body_replays'], attachment['wrapper_leaf_routes']) == (5, 16, 208, 8496)
for row in attachment['rows']:
    assert row['returncode'] == 0
    assert sha(row['original_receipt']) == row['original_receipt_sha256']
    assert sha(row['command'][2]) == row['source_snapshot_sha256']
    assert sha(row['command'][3]) == row['attached_sha256']
    assert sha(row['report']) == row['report_sha256']

production = wait_json(work / 'production-verification.json'); regressions = wait_json(work / 'regression-identity.json')
assert production['passed'] and regressions['passed']
assert production['compiler_sha256'] == regressions['compiler_sha256'] == compiler['sha256']
assert (production['original_ddr_timing_models'], production['expected_multiple_ddr_mmio_rejections'], production['complete_original_latency_compiles']) == (16, 5, 5)
assert (regressions['complete_compiles'], regressions['byte_identical_products'], regressions['relocated_resource_lists']) == (12, 135, 9)
for row in production['rows']:
    assert sha(row['receipt']) == row['receipt_sha256']
    assert row['source_bridge_and_clock_constructors_preserved']
    if row['dram']: assert sha(row['original_attachment_report']) == row['original_attachment_report_sha256']
    else: assert sha(row['previous_header_abi_report']) == row['previous_header_abi_report_sha256']
records = wait_json(work / 'validated/checks-results.json'); assert len(records) == 22
for row in records:
    assert row['compiler_sha256'] == compiler['sha256']
    assert sha(row['source_receipt']) == row['source_receipt_sha256']
    original = Path(row['source_receipt']).parent
    hashes({original / n: h for n, h in row['inputs'].items()})
    candidate = work / 'validated' / row['kind'] / row['name'] / 'candidate'
    hashes({candidate / n: h for n, h in row.get('products', {}).items()})
    hashes({candidate / n: h for n, h in row['debug_snapshots'].items()})
    if row['kind'] == 'regressions': assert row['returncode'] == 0
assert sha(root / '.classpath_cache/firechip.jar') == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'

implementation = [str(p.relative_to(cpp)) for p in sorted((cpp / 'test/Transforms/Inputs/MultiFASEDDDR').iterdir()) if p.is_file()]
implementation += ['CMakeLists.txt', 'test/MultiFASED.md', 'test/Transforms/MultiFASEDDDRRTLTest.py']
evidence = [work / n for n in ['build-status.json', 'compiler.json', 'native-test.json',
    'native-ctest-status.json', 'native-ctest.log', 'native-ctest-detail.log', 'legacy-build-status.json',
    'legacy-ctest-status.json', 'legacy-ctest.log', 'legacy-ctest-detail.log', 'emitter-build-status.json',
    'source-rtl-ctest-status.json', 'source-rtl-ctest.log', 'reference-scalac.json', 'reference-generations.json',
    'original-attachment-verification.json', 'production-verification.json', 'regression-identity.json',
    'validated/checks-results.json', 'production-rtl/verification.json', 'source-rtl/verification.json']]
evidence += [ci / 'verification.json']
record = dict(passed=True, completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    compiler_sha256=compiler['sha256'], native_test_sha256=native['sha256'], rtl_emitter_sha256=source['rtl_emitter_sha256'],
    native_configurations=32, native_models=120, exact_unit_helper_body_replays=1440, unit_wrapper_leaf_routes=57480,
    native_repeat_rejections=32, native_atomic_negatives=8, focused_legacy_header_ctests=6,
    source_rtl_cases=4, source_rtl_models=18, source_rtl_simulation_clocks=96008, source_outputs_checked=930,
    source_rtl_ci_ctests=1, portable_reproduction_bindings=bindings,
    original_ddr_timing_cases=5, original_ddr_timing_models=16, original_exact_helper_body_replays=208,
    original_wrapper_leaf_routes=8496, expected_multiple_ddr_mmio_rejections=5,
    complete_original_latency_compiles=5, unchanged_original_latency_hardware_and_headers=5,
    complete_regression_compiles=12, byte_identical_products=135, path_only_resource_lists=9,
    full_multiple_fased_supported=False, full_matrix_complete=False,
    scope='Independent per-constructor DDR timing dependency clusters and wrapper attachment, constructor-sized IDs, exact original-operation preservation and full original-source production RTL component comparisons. Five original DDR compiler cases now reach the explicit independent MMIO boundary. Five original LatencyPipe complete outputs remain unchanged. The source comparison is at target-request, functional-egress and runtime programming cuts; native extra internal observations are not source IO checks. Prototype standalone/production comparisons are retained separately and are not counted as additional unique configurations or CI clocks. No full multi-model DDR simulator, original TL width-chain equivalence or FPGA execution is claimed.',
    remaining_boundaries=['Independent DDR MMIO/bank attachment', 'Multi-model DDR driver headers',
        'Original TL width-chain equivalence', 'Optional physical host ID reuse',
        'Remaining eligible matrix and broader generator/parameter/profile/instrumentation/partition/platform axes'],
    implementation_sha256={**build['source_sha256'], **{n: sha(cpp / n) for n in implementation}},
    evidence={str(p.relative_to(root)): dict(path=str(p), sha256=sha(p)) for p in evidence})
(work / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({k: v for k, v in record.items() if k not in ('evidence', 'implementation_sha256')}, indent=2))

from pathlib import Path
import datetime
import hashlib
import json

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-ddr-mmio'
cpp = root / 'sims/firesim/sim/goldengate-circt'

def load(p): return json.loads(Path(p).read_text())
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()
def bind(hashes):
    for p, digest in hashes.items(): assert sha(p) == digest, p

compiler = load(work / 'compiler.json')
native = load(work / 'native-test.json')
header = load(work / 'header-test.json')
for tool in [compiler, native, header]: assert sha(tool['path']) == tool['sha256']
build = load(work / 'build-status.json'); assert build['returncode'] == 0
bind({cpp / p: h for p, h in build['source_sha256'].items()})
unit = load(work / 'native-ctest-status.json')
assert unit['returncode'] == 0 and unit['tool_sha256'] == native['sha256']
detail = (work / 'native-ctest-detail.log').read_text()
assert '32 configurations, 120 models, 240 helper replays, 104820 wrapper leaf routes, 64 repeats and 11 atomic negatives passed' in detail
legacy = load(work / 'legacy-ctest-status.json'); assert legacy['returncode'] == 0
assert '100% tests passed out of 6' in (work / 'legacy-ctest.log').read_text()
bind({root / '.local/goldengate-circt-tests' / p: h for p, h in legacy['tool_sha256'].items()})

original = load(work / 'original-attachment-verification.json')
assert original['passed'] and original['native_sha256'] == native['sha256']
assert (original['original_ddr_cases'], original['original_ddr_models'], original['exact_helper_body_replays'], original['wrapper_leaf_routes']) == (5, 16, 32, 14492)
for row in original['rows']:
    assert row['returncode'] == 0
    assert sha(row['command'][2]) == row['source_snapshot_sha256']
    assert sha(row['command'][3]) == row['attached_sha256']
    assert sha(row['report']) == row['report_sha256']

production = load(work / 'production-verification.json')
assert production['passed'] and production['compiler_sha256'] == compiler['sha256']
assert production['header_test_sha256'] == header['sha256']
assert (production['complete_original_compiles'], production['complete_ddr_cases'], production['complete_ddr_models']) == (10, 5, 16)
assert (production['compiled_ddr_read_entries'], production['compiled_ddr_write_entries']) == (1048, 488)
for row in production['rows']:
    assert sha(row['receipt']) == row['receipt_sha256']
    out = work / 'production-headers' / row['name']
    assert sha(out / 'abi/verification.json') == row['abi_report_sha256']
    abi = load(out / 'abi/verification.json'); assert abi['passed']; bind(abi['sha256'])
    if row['dram']:
        assert row['late_atomic_rejections'] == 5 and row['repeat_rejection']
        assert sha(out / 'fased.const.h') == row['independent_header_sha256']
        assert sha(out / 'native.log') == row['native_log_sha256']

checks = load(work / 'validated/checks-results.json'); assert len(checks) == 22
for row in checks:
    assert row['returncode'] == 0 and row['compiler_sha256'] == compiler['sha256']
    assert sha(row['source_receipt']) == row['source_receipt_sha256']
    bind({Path(row['source_receipt']).parent / p: h for p, h in row['inputs'].items()})
    candidate = work / 'validated' / row['kind'] / row['name'] / 'candidate'
    bind({candidate / p: h for p, h in row['products'].items()})
    bind({candidate / p: h for p, h in row['debug_snapshots'].items()})
regressions = load(work / 'regression-identity.json')
assert regressions['passed'] and regressions['compiler_sha256'] == compiler['sha256']
assert (regressions['complete_compiles'], regressions['byte_identical_products'], regressions['relocated_resource_lists']) == (12, 135, 9)

source = load(work / 'source-rtl/verification.json')
portable = root / '.local/goldengate-circt-tests/multi-fased-ddr-mmio-source-rtl'
ci = load(portable / 'verification.json')
ctest = load(work / 'source-rtl-ctest-status.json'); assert ctest['returncode'] == 0
bind(ctest['sha256'])
assert '100% tests passed out of 1' in (work / 'source-rtl-ctest.log').read_text()
bindings = []
for proof in [source, ci]:
    assert proof['passed'] and proof['native_test_sha256'] == native['sha256']
    assert proof['models'] == 18 and proof['total_simulation_clocks'] == 96008
    assert proof['test_sha256'] == sha(cpp / 'test/Transforms/MultiFASEDDDRMMIORTLTest.py')
    for row in proof['runs']: bind(row['sha256'])
for a, b in zip(source['runs'], ci['runs']):
    assert a['name'] == b['name'] and a['coverage'] == b['coverage']
    first = work / 'source-rtl' / a['name']; second = portable / b['name']
    for p in ['native.mlir', 'source.v', 'tb.sv']: assert sha(first / p) == sha(second / p), (a['name'], p)
    # emitSimulatorRTL records the exact input pathname. No broader whitespace,
    # identifier or RTL normalization is allowed for portability binding.
    assert (first / 'native.sv').read_text().replace(str(first / 'native.mlir'), 'INPUT') == (second / 'native.sv').read_text().replace(str(second / 'native.mlir'), 'INPUT')
    bindings.append(dict(name=a['name'], same_mlir=True, same_source=True, same_testbench=True,
        same_rtl_except_exact_input_path=True, same_transaction_coverage=True))

header_ci = load(root / '.local/goldengate-circt-tests/multi-fased-ddr-header/verification.json')
assert header_ci['passed'] and header_ci['tool_sha256'] == header['sha256']
assert (header_ci['models'], header_ci['late_atomic_rejections'], header_ci['repeat_rejections']) == (6, 10, 2)
assert load(work / 'header-fixture-ctest-status.json')['returncode'] == 0
for row in header_ci['cases']: bind(row['sha256'])

assert sha(root / '.classpath_cache/firechip.jar') == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
evidence = [work / p for p in ['build-status.json', 'native-ctest-status.json', 'native-ctest-detail.log',
    'original-attachment-verification.json', 'production-verification.json', 'regression-identity.json',
    'validated/checks-results.json', 'source-rtl/verification.json', 'source-rtl-ctest-status.json',
    'source-rtl-ctest.log', 'legacy-build-status.json', 'legacy-ctest-status.json', 'legacy-ctest.log',
    'header-fixture-ctest-status.json']]
evidence += [portable / 'verification.json', root / '.local/goldengate-circt-tests/multi-fased-ddr-header/verification.json']
implementation = [cpp / p for p in ['lib/Transforms/FASEDFRFCFSBridgeMMIO.cpp',
    'include/goldengate/FASEDFRFCFSBridgeMMIO.h', 'lib/Support/FASEDHeader.cpp',
    'test/Support/FASEDHeaderTest.cpp', 'test/Support/MultiFASEDHeaderTest.py',
    'test/Transforms/FASEDMultiDDRTest.cpp', 'test/Transforms/FASEDMultiDDRMMIOTest.cpp',
    'test/Transforms/MultiFASEDDDRMMIORTLTest.py', 'CMakeLists.txt', 'test/MultiFASED.md']]
implementation += [root / 'automation/config_matrix/reference/MultiFASEDDDRMMIOReference.scala']
for directory in ['test/Transforms/Inputs/MultiFASEDDDRMMIO', 'test/Support/Inputs/MultiFASEDDDRHeader']:
    implementation += [p for p in sorted((cpp / directory).iterdir()) if p.is_file()]
record = dict(passed=True, completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    compiler_sha256=compiler['sha256'], native_test_sha256=native['sha256'], header_test_sha256=header['sha256'],
    native_configurations=32, native_models=120, exact_helper_body_replays=240, unit_wrapper_leaf_routes=104820,
    native_repeat_rejections=64, native_atomic_negatives=11, original_ddr_cases=5, original_ddr_models=16,
    original_exact_helper_body_replays=32, original_wrapper_leaf_routes=14492,
    complete_original_compiles=10, complete_original_models=32,
    complete_ddr_compiles=5, compiled_ddr_read_entries=1048, compiled_ddr_write_entries=488,
    full_ddr_header_atomic_rejections=25, full_ddr_header_repeat_rejections=5,
    complete_regression_compiles=12, byte_identical_products=135, path_only_resource_lists=9,
    source_rtl_cases=4, source_rtl_models=18, source_rtl_simulation_clocks=96008,
    source_outputs_checked=sum(r['source_outputs_checked'] for r in source['runs']),
    portable_reproduction_bindings=bindings, compact_header_fixture_models=6,
    compact_header_atomic_rejections=10, compact_header_repeat_rejections=2, focused_legacy_ctests=6,
    full_matrix_complete=False,
    scope='Independent DDR MMIO, MCRFile transport and driver headers; full original compiler outputs for five DDR and five LatencyPipe configurations. Original full-snapshot preservation, source register catalogue ABI checks and joined original Scala timing/Widget/MCRFile comparisons use distinct evidence. Target requests, functional egress, targetFire and host-response observations are explicit source-comparison cuts. Portable replays do not add unique configurations or clocks. No complete simulator/FPGA execution or original TileLink width-chain equivalence is claimed.',
    remaining_boundaries=['Original TileLink width-chain equivalence', 'Optional physical host ID reuse',
        'Vitis and unresolved target failures', 'Remaining eligible targets and generator/parameter/profile/instrumentation/partition/platform matrix'],
    implementation_sha256={str(p.relative_to(root)): sha(p) for p in implementation},
    evidence={str(p.relative_to(root)): sha(p) for p in evidence})
(work / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({k: v for k, v in record.items() if k not in ['implementation_sha256', 'evidence']}, indent=2))

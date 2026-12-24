from pathlib import Path
import datetime
import hashlib
import json

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-headers'
cpp = root / 'sims/firesim/sim/goldengate-circt'
cache = {}

def load(path):
    return json.loads(Path(path).read_text())

def sha(path):
    path = Path(path).resolve()
    stat = path.stat()
    key = (path, stat.st_size, stat.st_mtime_ns)
    if key not in cache:
        h = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(block)
        cache[key] = h.hexdigest()
    return cache[key]

def check_hashes(hashes):
    for path, digest in hashes.items():
        assert sha(path) == digest, path

compiler = load(work / 'compiler.json')
native = load(work / 'native-test.json')
for tool in (compiler, native):
    assert sha(tool['path']) == tool['sha256']
build = load(work / 'build-status.json')
assert build['returncode'] == 0
check_hashes({cpp / n: h for n, h in build['source_sha256'].items()})
prior = load(root / '.local/config-matrix/multi-fased-xbar/build-status.json')
changed_cpp = sorted(n for n, h in prior['source_sha256'].items()
                     if sha(cpp / n) != h)
assert changed_cpp == ['lib/Support/FASEDHeader.cpp', 'test/Support/FASEDHeaderTest.cpp']

ctest = load(work / 'final-header-ctest-status.json')
assert ctest['returncode'] == 0 and ctest['tool_sha256'] == native['sha256']
assert '100% tests passed out of 2' in (work / 'final-header-ctest.log').read_text()
fixtures_path = root / '.local/goldengate-circt-tests/multi-fased-header/verification.json'
fixtures = load(fixtures_path)
assert fixtures['passed'] and fixtures['tool_sha256'] == native['sha256']
assert (fixtures['models'], fixtures['late_atomic_rejections'], fixtures['repeat_rejections']) == (6, 10, 2)
assert fixtures['test_sha256'] == sha(cpp / 'test/Support/MultiFASEDHeaderTest.py')
assert fixtures['provenance_sha256'] == sha(cpp / 'test/Support/Inputs/MultiFASEDHeader/provenance.json')
for case in fixtures['cases']:
    check_hashes(case['sha256'])

snapshots = load(work / 'snapshot-verification.json')
production = load(work / 'production-verification.json')
regressions = load(work / 'regression-identity.json')
assert snapshots['passed'] and production['passed'] and regressions['passed']
assert snapshots['native_sha256'] == sha(work / ('native-test-' + snapshots['native_sha256']))
assert (snapshots['original_target_profile_cases'], snapshots['models'], snapshots['late_atomic_rejections']) == (5, 16, 25)
assert production['compiler_sha256'] == regressions['compiler_sha256'] == compiler['sha256']
assert (production['complete_original_multiple_model_compiles'], production['complete_original_latency_models'], production['expected_multiple_ddr_timing_rejections']) == (5, 16, 5)
assert (production['compiled_read_address_entries'], production['compiled_write_address_entries'], production['pre_header_hardware_ir_byte_identical_cases']) == (336, 80, 5)
assert (regressions['complete_compiles'], regressions['byte_identical_products'], regressions['relocated_resource_lists']) == (12, 135, 9)
for row in snapshots['rows']:
    assert row['returncode'] == 0 and row['late_atomic_rejections'] == 5
    assert sha(row['command'][2]) == row['snapshot_sha256']
    assert sha(row['command'][3]) == row['header_sha256']
    abi_path = work / 'snapshots' / row['name'] / 'abi/verification.json'
    assert sha(abi_path) == row['abi_report_sha256']
    abi = load(abi_path)
    assert abi['passed'] and abi['models'] == row['models']
    check_hashes(abi['sha256'])
for row in production['rows']:
    assert sha(row['receipt']) == row['receipt_sha256']
    if row['dram']:
        continue
    assert row['source_bridge_and_clock_constructors_preserved'] and row['pre_header_ir_byte_identical_to_crossbar_epoch']
    assert sha(row['abi_report']) == row['abi_report_sha256']
    abi = load(row['abi_report'])
    assert abi['passed'] and abi['models'] == row['models']
    check_hashes(abi['sha256'])
records = load(work / 'validated/checks-results.json')
assert len(records) == 22
for row in records:
    assert row['compiler_sha256'] == compiler['sha256']
    assert sha(row['source_receipt']) == row['source_receipt_sha256']
    source = Path(row['source_receipt']).parent
    check_hashes({source / n: h for n, h in row['inputs'].items()})
    candidate = work / 'validated' / row['kind'] / row['name'] / 'candidate'
    check_hashes({candidate / n: h for n, h in row.get('products', {}).items()})
    check_hashes({candidate / n: h for n, h in row['debug_snapshots'].items()})
    if row['kind'] == 'regressions':
        assert row['returncode'] == 0
assert sha(root / '.classpath_cache/firechip.jar') == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'

evidence_paths = [work / n for n in ['build-status.json', 'compiler.json', 'native-test.json',
    'final-header-ctest-status.json', 'final-header-ctest.log', 'production-verification.json',
    'snapshot-verification.json', 'regression-identity.json', 'validated/checks-results.json']]
evidence_paths += [fixtures_path, root / '.local/config-matrix/multi-fased-xbar/verification.json']
implementation = ['lib/Support/FASEDHeader.cpp', 'test/Support/FASEDHeaderTest.cpp',
    'test/Support/MultiFASEDHeaderTest.py', 'CMakeLists.txt', 'test/MultiFASED.md']
implementation += [str(p.relative_to(cpp)) for p in sorted((cpp / 'test/Support/Inputs/MultiFASEDHeader').iterdir()) if p.is_file()]
record = dict(passed=True, completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    compiler_sha256=compiler['sha256'], native_test_sha256=native['sha256'],
    complete_original_multiple_model_compiles=5, complete_original_latency_models=16,
    compiled_read_address_entries=336, compiled_write_address_entries=80,
    pre_header_hardware_ir_byte_identical_cases=5, expected_multiple_ddr_timing_rejections=5,
    complete_regression_compiles=12, byte_identical_products=135, path_only_resource_lists=9,
    full_snapshot_cases=5, full_snapshot_models=16, full_snapshot_atomic_rejections=25,
    full_snapshot_repeat_rejections=5, full_snapshot_producer_sha256=snapshots['native_sha256'],
    focused_header_ctests=2, legacy_atomic_rejections=58, compact_fixture_cases=2,
    compact_fixture_models=6, compact_fixture_atomic_rejections=10, compact_fixture_repeat_rejections=2,
    changed_cpp_since_crossbar_checkpoint=changed_cpp,
    hardware_binding='All five complete original LatencyPipe pre-header FPGATop snapshots are byte identical to the immutable 40563bf6 crossbar epoch. All C++/header sources from that epoch are unchanged except software header generation and its native test. The prior component/source RTL evidence retains its own producer hashes; it is not counted as a new simulation.',
    scope='Five complete original-target native compiles and all final products, exact original bridge/clock constructor preservation, compiled recording-registry ABI checks, full-snapshot atomicity and two projected interface CTests. Projection CLI was added after the full-snapshot test; its producer is recorded separately. No full runtime/FPGA execution or original TileLink width-chain cycle-equivalence is claimed.',
    full_multiple_fased_supported=False, full_matrix_complete=False,
    remaining_boundaries=['Independent multiple DDR timing pipelines', 'Original TL width-chain equivalence',
        'Optional physical host ID reuse', 'Remaining named targets and generator/parameter/profile/instrumentation/partition/platform axes'],
    implementation_sha256={n: sha(cpp / n) for n in implementation},
    evidence={str(p.relative_to(root)): dict(path=str(p), sha256=sha(p)) for p in evidence_paths})
(work / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({k: v for k, v in record.items() if k not in ('evidence', 'implementation_sha256')}, indent=2))

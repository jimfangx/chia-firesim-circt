from pathlib import Path
import datetime, hashlib, json, shutil

r = Path.cwd()
w = r / '.local/config-matrix/fpga-managed-routing'
b = r / '.local/goldengate-circt-tests'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p): return json.loads(Path(p).read_text())

libraries = []
old_sources = {}
old_objects = {}
for name in ['fpga-managed-catalog', 'fpga-managed-control', 'fpga-managed-router']:
    receipt = r / '.local/config-matrix' / name / 'verification.json'
    proof = read(receipt)
    assert proof['passed']
    archive = Path(proof['source_executable_archive'])
    assert sha(archive) == proof['source_executable_archive_sha256']
    manifest = read(archive)
    libraries.append(dict(receipt=str(receipt), receipt_sha256=sha(receipt),
                          archive=str(archive), archive_sha256=sha(archive)))
    for row in manifest['files']:
        old_sources[(row['original'], row['sha256'])] = row['snapshot']
    for row in manifest.get('linked_objects', manifest.get('standalone_verifier_linked_objects', [])):
        old_objects[row['path']] = row['sha256']

build = read(w / 'cmake-build.json')
assert build['returncode'] == 0 and build['unchanged_during_build'] and build['protected_artifacts_preserved']
for name, digest in build['source_sha256'].items(): assert sha(name) == digest, name
for name, digest in build['protected_sha256'].items(): assert sha(name) == digest, name
for name, digest in build['binary_sha256'].items(): assert sha(name) == digest, name
ctest = read(w / 'ctest-status.json')
assert ctest['returncode'] == 0 and ctest['tests'] == 4
assert sha(w / 'ctest.log') == ctest['log_sha256']
assert sha(w / 'ctest-detail.log') == ctest['detail_sha256']
unit = read(w / 'unit-verification.json')
assert unit['passed'] and unit['atomic_negatives'] == 16 and unit['serialization_round_trips'] == 2
assert sha(w / 'routing-probe') == unit['binary_sha256']
production = read(w / 'production-roundtrip-verification.json')
assert production['passed'] and sha(w / 'production-probe') == production['binary_sha256']
for suffix, digest in production['byte_identical_products'].items():
    assert sha(w / ('production' + suffix)) == sha(w / ('production-roundtrip' + suffix)) == digest
actual = read(w / 'production.json')
assert actual['passed'] and actual['boundWidgets'] == 2 and actual['unboundWidgets'] == 10
assert actual['globalRegions'] == 12 and actual['originalModulesPreserved'] == 1398
assert actual['constructorsPreserved'] == 9 and actual['completeDriverEmissionRejected']
print_run = read(w / 'print-run.json')
assert print_run['returncode'] == 0 and sha(w / 'print-header-probe') == print_run['binary_sha256']
assert sha(w / 'production.mlir') == print_run['input_sha256']
driver = read(w / 'print-driver.json')
assert driver['passed'] and driver['atomicNegatives'] == 6
abi = read(w / 'print-constructor-verification.json')
assert abi['passed'] and abi['constructor'] == driver['expectedConstructor']
assert sha(w / 'print-constructor') == abi['binary_sha256']
for field in ['runtime_header_sha256', 'evidence_sha256']:
    for name, digest in abi[field].items(): assert sha(name) == digest, name
main = read(w / 'main-regression-verification.json')
assert main['passed'] and len(main['byte_identical_products']) == 11 and len(main['path_only_products']) == 1
assert sha(b / 'goldengate-circt') == main['compiler_sha256']
for name, digest in main['current_products'].items(): assert sha(w / 'main-regression' / name) == digest, name
fixtures = read(w / 'cmake-fixture-verification.json')
assert fixtures['passed'] and len(fixtures['cases']) == 3
assert sha(b / 'goldengate-fpga-managed-control-routing-test') == fixtures['binary_sha256']
for case in fixtures['cases']:
    assert len(case['byte_identical_products']) == 3 and len(case['path_only_products']) == 1
    for name, digest in case['byte_identical_products'].items(): assert sha(name) == digest, name
    for name, row in case['path_only_products'].items(): assert sha(name) == row['original_sha256'], name

objects = {}
for filename, binary in [('native-build.json', 'routing-probe'),
                         ('production-build.json', 'production-probe'),
                         ('print-build.json', 'print-header-probe')]:
    receipt = read(w / filename)
    assert sha(w / binary) == receipt['binary_sha256']
    if isinstance(receipt.get('source_sha256'), dict):
        for name, digest in receipt['source_sha256'].items(): assert sha(name) == digest, name
    for token in receipt['commands'][-1]:
        if not token.endswith('.o'): continue
        path = Path(token)
        if not path.is_absolute(): path = b / path
        digest = sha(path)
        if path.parent != w: assert old_objects[str(path)] == digest, path
        objects[str(path)] = digest

# Combined RTL tests run independently for much longer than this checkpoint.
# Retain only completed case verdicts, explicitly excluding pending cases.
rtl = []
for path in sorted((w / 'integration').glob('*/verification.json')):
    case = read(path)
    assert case['passed']
    for name, digest in case['evidence_sha256'].items(): assert sha(name) == digest, name
    rtl.append(case)

epoch = w / 'epochs' / sha(w / 'print-header-probe')
epoch.mkdir(parents=True, exist_ok=False)
paths = []
source_references = []
for name, digest in build['source_sha256'].items():
    previous = old_sources.get((name, digest))
    if previous:
        assert sha(previous) == digest, previous
        source_references.append(dict(original=name, snapshot=previous, sha256=digest))
    else:
        paths.append(Path(name))
source = r / 'sims/firesim/sim/goldengate-circt'
paths += [source / 'test/Transforms' / name for name in
          ['FPGAManagedControlRoutingTest.md', 'FPGAManagedPrintHeaderTest.md']]
paths += [Path(name) for name in abi['runtime_header_sha256']]
paths += [p for p in w.iterdir() if p.is_file() and p.suffix in
          ['.py', '.cpp', '.inc', '.h', '.json', '.log', '.mlir', '.tsv', '.txt']]
paths += [w / name for name in ['routing-probe', 'production-probe', 'print-header-probe', 'print-constructor']]
paths += [Path(name) for name in build['binary_sha256']]
for folder in ['integration', 'cmake-fixtures']:
    paths += [p for p in (w / folder).rglob('*') if p.is_file() and 'obj' not in p.parts
              and p.suffix in ['.json', '.log', '.tsv', '.sv', '.v', '.mlir', '.h']]
paths += [w / 'before-roundtrip-fix' / name for name in
          ['manifest.json', 'diagnose.log', 'FPGAManagedControlRouting.cpp',
           'FPGAManagedStreamEngine.cpp', 'FPGAManagedPrintHeader.cpp',
           'FPGAManagedControlRoutingTest.cpp']]
files = []
for p in dict.fromkeys(paths):
    dest = epoch / 'files' / p.relative_to(r)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, dest)
    digest = sha(p)
    assert sha(dest) == digest
    files.append(dict(original=str(p), snapshot=str(dest), sha256=digest, bytes=p.stat().st_size))
manifest = epoch / 'manifest.json'
manifest.write_text(json.dumps(dict(files=files, reused_source_files=source_references,
    linked_objects=[dict(path=name, sha256=digest) for name, digest in objects.items()],
    source_libraries=libraries), indent=2) + '\n')
evidence = ['cmake-build.json', 'ctest-status.json', 'unit-verification.json',
            'production-roundtrip-verification.json', 'print-run.json', 'print-driver.json',
            'print-constructor-verification.json', 'main-regression-verification.json',
            'cmake-fixture-verification.json']
proof = dict(passed=True,
    scope='Global full-Nasti control routing and selected actual raw Print plus engine binding; parsed-IR validation, allocated Print runtime constructor ABI, CMake integration and CPU compiler preservation. Ten other actual widget lanes remain explicit and unbound. Combined real-engine/global-MMIO RTL cases use register-only non-stream fixtures and are listed only when terminal and passing.',
    production=actual, atomic_routing_negatives=16, serialization_round_trips=2,
    print_atomic_negatives=6, print_constructor=abi['constructor'],
    ctests=4, cmake_integration_complete=True, complete_compiler_preservation=True,
    complete_compiler_byte_identical_products=11, complete_compiler_path_only_products=1,
    official_cmake_fixture_geometries=3, official_fixture_ir_and_header_byte_identical=True,
    official_fixture_sv_difference='Input MLIR filename in source-location comments only.',
    completed_combined_rtl_cases=[dict(label=x['label'], coverage=x['coverage']) for x in rtl],
    combined_rtl_all_cases_complete=len(rtl)==3,
    protected_active_verifier_artifacts=build['protected_sha256'],
    source_executable_archive=str(manifest), source_executable_archive_sha256=sha(manifest),
    evidence_sha256={str(w / name): sha(w / name) for name in evidence},
    promoted_compiler_sha256='41c52bf9526903fb6597a8b6e703d91c0c6351196df759871f29a60a1db6006c',
    compiler_main_fpga_selection_complete=False, production_widget_binding_complete=False,
    complete_driver_registry_complete=False, platform_cdc_complete=False,
    vitis_whole_compiler_supported=False, full_matrix_complete=False,
    remaining=['Connect the ten remaining actual production widget banks, preserving complete bridge/target behavior.',
               'Emit complete allocated TracerV and remaining bridge driver registry.',
               'Select FPGA-managed streams in compiler main before CPU queues; finish FPGATop/shim/CDC.',
               'Complete remaining combined RTL cases and whole-platform compiler probes.',
               'Continue all eligible target, option and platform coverage and resolve discovered failures.'],
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w / 'verification.json').write_text(json.dumps(proof, indent=2) + '\n')
print('Routing/Print checkpoint:', len(files), 'snapshots,', len(source_references),
      'reused source snapshots,', len(rtl), 'completed combined RTL cases', flush=True)

from pathlib import Path
import datetime, hashlib, json, shutil
r = Path.cwd()
w = r/'.local/config-matrix/fpga-managed-trace-header'
b = r/'.local/goldengate-circt-tests'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
parent_path = r/'.local/config-matrix/fpga-managed-trace-routing/verification.json'
parent = read(parent_path)
library = Path(parent['source_executable_archive'])
assert parent['passed'] and sha(library) == parent['source_executable_archive_sha256']
manifest = read(library)
source_map = {(row['original'],row['sha256']):row['snapshot']
              for row in manifest['files']+manifest['reused_source_files']}
build = read(w/'cmake-build.json')
assert build['returncode'] == 0 and build['unchanged_during_build'] and build['protected_artifacts_preserved']
for field in ['source_sha256','binary_sha256','protected_sha256']:
    for name,digest in build[field].items(): assert sha(name) == digest, name
assert (w/'fixed-header.cpp').read_bytes() == (r/'sims/firesim/sim/goldengate-circt/lib/Support/FPGAManagedTracerVHeader.cpp').read_bytes()
assert read(w/'fixed-header-build.json')['source_sha256'] == sha(w/'fixed-header.cpp')
assert read(w/'fixed-header-build.json')['object_sha256'] == sha(w/'fixed-header.o')
run = read(w/'run.json')
driver = read(w/'trace-driver.json')
probe = read(w/'build.json')
assert run['returncode'] == 0 and driver['passed'] and driver['atomicNegatives'] == 22
assert sha(w/'header-probe') == run['binary_sha256'] == probe['binary_sha256']
assert sha(w/'header-probe.cpp') == probe['source_sha256']
assert len(driver['failures']) == 22 and len({row['case'] for row in driver['failures']}) == 22
assert all(row['diagnostic'] for row in driver['failures'])
assert (w/'header.log').read_text().count('\nPASS ') == 22
assert sha(r/'.local/config-matrix/fpga-managed-trace-routing/production.mlir') == run['input_sha256']
abi = read(w/'constructor-verification.json')
assert abi['passed'] and abi['constructor'] == driver['expectedConstructor']
assert abi['constructor']['index'] == abi['constructor']['stream'] == 0
for field in ['evidence_sha256','runtime_header_sha256']:
    for name,digest in abi[field].items(): assert sha(name) == digest, name
assert sha(w/'constructor') == abi['binary_sha256']
banks = read(w/'bank-preservation-verification.json')
assert banks['passed'] and len(banks['cases']) == 24
assert sha(w/'before/trigger.o') == banks['old_trigger_sha256']
assert sha(w/'trigger.o') == banks['new_trigger_sha256']
assert read(w/'trigger-build.json')['source_sha256'] == sha(r/'sims/firesim/sim/goldengate-circt/lib/Transforms/TracerVTriggerConfig.cpp')
for case in banks['cases']:
    assert sha(w/'old-banks-output'/case['name']) == sha(w/'new-banks-output'/case['name']) == case['sha256']
ctest = read(w/'ctest-status.json')
assert ctest['returncode'] == 0 and ctest['tests'] == 1
assert sha(w/'ctest.log') == ctest['log_sha256'] and sha(w/'ctest-detail.log') == ctest['detail_sha256']
main = read(w/'main-regression-verification.json')
assert main['passed'] and len(main['byte_identical_products']) == 11 and len(main['path_only_products']) == 1
assert main['compiler_sha256'] == sha(b/'goldengate-circt')
for name,digest in main['current_products'].items(): assert sha(w/'main-regression'/name) == digest, name
alternate = read(w/'print-first-verification.json')
assert alternate['passed']
for name,digest in alternate['evidence_sha256'].items(): assert sha(name) == digest, name
alternate_abi = read(w/'print-first/constructor-verification.json')
assert alternate_abi['passed'] and alternate_abi['constructor']['index'] == 0 and alternate_abi['constructor']['stream'] == 1
for field in ['evidence_sha256','runtime_header_sha256']:
    for name,digest in alternate_abi[field].items(): assert sha(name) == digest, name
assert sha(w/'print-first/constructor') == alternate_abi['binary_sha256']
official = read(w/'cmake-api-verification.json')
assert official['passed'] and len(official['cases']) == 2
assert sha(w/'cmake-emit-header') == official['binary_sha256']
for case in official['cases']:
    out = w/('cmake-'+case['label']+'.const.h')
    selected = w/'trace-driver.const.h' if case['label']=='trace-first' else w/'print-first/trace-driver.const.h'
    assert out.read_bytes() == selected.read_bytes() and sha(out) == case['byte_identical_header_sha256']
for row in official['linked_objects']: assert sha(row['path']) == row['sha256'], row['path']
combined_path = r/'.local/config-matrix/fpga-managed-routing/combined-verification.json'
combined = read(combined_path)
assert combined['passed'] and combined['cases'] == 3
combined_archive = Path(combined['source_executable_archive'])
assert sha(combined_archive) == combined['source_executable_archive_sha256']

epoch = w/'epochs'/sha(w/'header-probe')
epoch.mkdir(parents=True,exist_ok=False)
paths = []; reused = []
for name,digest in build['source_sha256'].items():
    old = source_map.get((name,digest))
    if old:
        assert sha(old) == digest, old
        reused.append(dict(original=name,snapshot=old,sha256=digest))
    else: paths.append(Path(name))
paths += [r/'sims/firesim/sim/goldengate-circt/test/Transforms/FPGAManagedTracerVHeaderTest.md']
paths += [p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h']]
paths += [w/name for name in ['header-probe','old-banks','new-banks','constructor','cmake-emit-header']]
paths += [Path(name) for name in build['binary_sha256']]
paths += [Path(name) for name in abi['runtime_header_sha256']]
for directory in ['before','before-fieldref-fix','observation-rejection-investigation',
                  'initial-invalid-flow-mutation','initial-segfault','initial-dangling-json-label',
                  'old-banks-output','new-banks-output','print-first']:
    paths += [p for p in (w/directory).rglob('*') if p.is_file()
              and p.suffix in ['.py','.cpp','.json','.log','.h','.txt','.tsv','.mlir']]
paths += [w/'before/trigger.o', w/'print-first/production-probe', w/'print-first/constructor']
paths += [p for p in (w/'print-first/original-allocation').rglob('*.class')]
files = []
for path in dict.fromkeys(paths):
    dest = epoch/'files'/path.relative_to(r)
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(path,dest)
    digest = sha(path); assert sha(dest) == digest
    files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
archive = epoch/'manifest.json'
archive.write_text(json.dumps(dict(files=files,reused_source_files=reused,
    official_linked_objects=official['linked_objects'],
    parent_archive=str(library),parent_archive_sha256=sha(library),
    combined_archive=str(combined_archive),combined_archive_sha256=sha(combined_archive)),indent=2)+'\n')
evidence = ['run.json','trace-driver.json','constructor-verification.json',
    'bank-preservation-verification.json','cmake-build.json','ctest-status.json',
    'main-regression-verification.json','print-first-verification.json','cmake-api-verification.json']
result = dict(passed=True,
    scope='Allocated ordinary FPGA-managed TracerV driver validation and constructor ABI on two real source registration orders, with complete trigger/MCR regeneration, unique control paths and source clocks, masked observation checks, and atomic rejection. This selected stage still has nine unbound production widget lanes.',
    atomic_negatives=22, trigger_bank_preserved_constructor_variants=24,
    trace_first_constructor=abi['constructor'], print_first_constructor=alternate_abi['constructor'],
    actual_runtime_abi_cases=2, official_cmake_api_cases=2,
    original_scala_alternate_allocation_regions=12,
    legacy_cpu_tracerv_ctest_passed=True,
    complete_compiler_byte_identical_products=11,complete_compiler_path_only_products=1,
    cmake_integration_complete=True, combined_router_engine_rtl_geometries=3,
    combined_verification=str(combined_path),combined_verification_sha256=sha(combined_path),
    source_executable_archive=str(archive),source_executable_archive_sha256=sha(archive),
    evidence_sha256={str(w/name):sha(w/name) for name in evidence},
    allocated_tracerv_driver_complete=True, production_widgets_bound=3,production_widgets_unbound=9,
    complete_driver_registry_complete=False,compiler_main_fpga_selection_complete=False,
    platform_cdc_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,
    remaining=['Construct and connect the nine remaining actual widget banks without CPU stream queues.',
               'Emit and validate the remaining global driver registry; select FPGA streams in compiler main.',
               'Finish FPGATop/shim/CDC and whole-platform probes; continue the complete eligible config/option/platform inventory and matrix.'],
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
for row in files+reused: assert sha(row['snapshot']) == row['sha256'], row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(archive),
    archive_sha256=sha(archive),snapshots=len(files)+len(reused)),indent=2)+'\n')
print('Allocated TracerV checkpoint: 22 atomic negatives, 24 preserved banks, both source orders/runtime ABIs, official CMake API, legacy test and complete compiler preservation;',len(files)+len(reused),'snapshots validated',flush=True)

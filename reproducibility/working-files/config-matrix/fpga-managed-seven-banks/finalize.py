from pathlib import Path
import datetime, hashlib, json, shutil
r = Path.cwd()
w = r/'.local/config-matrix/fpga-managed-seven-banks'
b = r/'.local/goldengate-circt-tests'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
parent_path = r/'.local/config-matrix/fpga-managed-trace-header/verification.json'
parent = read(parent_path)
archive = Path(parent['source_executable_archive'])
assert parent['passed'] and sha(archive) == parent['source_executable_archive_sha256']
assert read(r/'.local/config-matrix/fpga-managed-trace-header/archive-validation.json')['passed']
parent_manifest = read(archive)
root_sources = read(r/'.local/config-matrix/fpga-managed-trace-header/cmake-build.json')['source_sha256']
for name,digest in root_sources.items(): assert sha(name) == digest,name
build = read(w/'build.json'); run = read(w/'run.json'); production = read(w/'production.json')
assert run['returncode'] == 0 and production['passed']
assert production['boundWidgets'] == 7 and production['unboundWidgets'] == 5
assert production['globalRegions'] == 12 and production['constructorsPreserved'] == 9
assert production['originalModulesPreserved'] == 1414 and production['completeDriverEmissionRejected']
assert sha(w/'production-probe') == run['binary_sha256'] == build['binary_sha256']
for name,digest in build['source_sha256'].items(): assert sha(name) == digest,name
for name,digest in run['input_sha256'].items(): assert sha(name) == digest,name
headers = read(w/'header-verification.json')
assert headers['passed'] and len(headers['byte_identical_products']) == 4
assert sha(w/'check-headers') == headers['binary_sha256']
assert sha(w/'check-headers.cpp') == headers['source_sha256']
assert sha(w/'production.mlir') == headers['input_sha256']
for name,digest in headers['byte_identical_products'].items(): assert sha(name) == digest,name
regions = (w/'production.regions.tsv').read_bytes()
assert regions == (r/'.local/config-matrix/fpga-managed-trace-routing/production.regions.tsv').read_bytes()
objects = {}
for command in [build['commands'][-1],headers['commands'][1]]:
    for token in command:
        if not token.endswith('.o'): continue
        path = Path(token); path = path if path.is_absolute() else b/path
        objects[str(path)] = sha(path)
epoch = w/'epochs'/sha(w/'production-probe')
epoch.mkdir(parents=True,exist_ok=False)
paths = [p for p in w.iterdir() if p.is_file() and p.suffix in
         ['.py','.cpp','.json','.log','.h','.tsv','.mlir']]
paths += [w/'production-probe',w/'check-headers']
files = []
for path in paths:
    dest = epoch/'files'/path.relative_to(r)
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(path,dest)
    digest = sha(path); assert sha(dest) == digest
    files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
manifest = epoch/'manifest.json'
manifest.write_text(json.dumps(dict(files=files,linked_objects=objects,
    parent_archive=str(archive),parent_archive_sha256=sha(archive),
    native_source_sha256=root_sources),indent=2)+'\n')
proof = dict(passed=True,
    scope='Selected actual instrumented Rocket U250+Print producer replay. Clock, Reset, UART (including byte queues), PeekPoke, Print, TracerV and the ordinary FPGA-managed stream engine are materialized and connected to the complete original-Scala-validated global allocation. Five remaining actual widget lanes remain explicit; this is not a complete platform compile or runtime behavioral equivalence check for all seven bridges.',
    production=production,source_registration_and_regions_unchanged=True,
    engine_print_trace_collateral_byte_identical=True,
    actual_cmake_main_implementations=True,bridge_driver_validation_read_only=True,
    source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),
    evidence_sha256={str(w/name):sha(w/name) for name in ['build.json','run.json','production.json','header-verification.json']},
    remaining_widget_banks=['SimulationMaster_0','TSIBridgeModule_0','BlockDevBridgeModule_0','FASEDMemoryTimingModel_0','LoadMemWidget_0'],
    complete_driver_registry_complete=False,compiler_main_fpga_selection_complete=False,
    platform_cdc_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files: assert sha(row['snapshot']) == row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(manifest),
    archive_sha256=sha(manifest),snapshots=len(files),linked_objects=len(objects)),indent=2)+'\n')
print('Seven-bank checkpoint validated:',len(files),'snapshots,',len(objects),
      'linked objects; five explicit banks and full platform integration remain pending',flush=True)

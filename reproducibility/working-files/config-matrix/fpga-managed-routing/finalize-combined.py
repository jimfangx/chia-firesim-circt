from pathlib import Path
import datetime, hashlib, json, shutil
r = Path.cwd()
w = r / '.local/config-matrix/fpga-managed-routing'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
proof = read(w/'integration-verification.json')
fixtures = read(w/'cmake-fixture-verification.json')
assert proof['passed'] and fixtures['passed'] and len(proof['cases']) == len(fixtures['cases']) == 3
coverage = {}
paths = [w/'integration-verification.json', w/'cmake-fixture-verification.json',
         w/'integration-generation.json', w/'check-integration.py',
         w/'check-cmake-fixtures.py', Path(__file__)]
for row in proof['cases']:
    assert row['passed'] and row['widgets'] == 12 and row['register_only_words'] == 110
    assert row['global_engine_base'] == 448
    assert row['coverage']['words'] == 325 and row['coverage']['aw'] == row['coverage']['b'] == 7
    for name, digest in row['evidence_sha256'].items(): assert sha(name) == digest, name
    out = w/'integration'/row['label']
    assert 'Verilog $finish' in (out/'run.log').read_text()
    paths += [out/'obj/Vtb', out/'verification.json', out/'run.log', out/'build.log']
    paths += [Path(name) for name in row['evidence_sha256']]
    paths += [out/name for name in ['native.regions.tsv', 'registration.tsv', 'sources.tsv',
                                   'native.engine.const.h', 'source-engine.const.h']]
    for key, value in row['coverage'].items(): coverage[key] = coverage.get(key, 0) + value
for row in fixtures['cases']:
    out = w/'cmake-fixtures'/row['label']
    for name, digest in row['byte_identical_products'].items():
        replay = out/Path(name).name
        assert sha(name) == sha(replay) == digest, name
        paths += [Path(name), replay]
    for name, record in row['path_only_products'].items():
        original, replay = Path(name), out/Path(name).name
        assert sha(original) == record['original_sha256'] and sha(replay) == record['replay_sha256']
        a = original.read_text(); b = replay.read_text()
        original_name = str(original.with_suffix('.mlir'))
        replay_name = str(replay.with_suffix('.mlir'))
        for text, filename in [(a, original_name), (b, replay_name)]:
            for line in text.splitlines():
                if filename in line: assert '//' in line and line.index(filename) > line.index('//')
        assert a.replace(original_name, '<INPUT>') == b.replace(replay_name, '<INPUT>')
        paths += [original, replay]
libraries = []
for name in ['fpga-managed-control', 'fpga-managed-router']:
    receipt = r/'.local/config-matrix'/name/'verification.json'
    item = read(receipt); archive = Path(item['source_executable_archive'])
    assert item['passed'] and sha(archive) == item['source_executable_archive_sha256']
    libraries.append(dict(receipt=str(receipt), receipt_sha256=sha(receipt),
                          archive=str(archive), archive_sha256=sha(archive)))
epoch = w/'combined-epochs'/sha(w/'integration-verification.json')
epoch.mkdir(parents=True, exist_ok=False)
files = []
for path in dict.fromkeys(paths):
    dest = epoch/'files'/path.relative_to(r)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)
    digest = sha(path); assert sha(dest) == digest
    files.append(dict(original=str(path), snapshot=str(dest), sha256=digest))
archive = epoch/'manifest.json'
archive.write_text(json.dumps(dict(files=files, source_libraries=libraries), indent=2)+'\n')
result = dict(passed=True, scope=proof['scope'], cases=3,
    geometries=[dict(label=x['label'], address_bits=y['address_bits'], id_bits=y['id_bits'])
                for x, y in zip(proof['cases'], read(w/'integration-generation.json')['cases'])],
    coverage=coverage, actual_checked_ground_values=True,
    non_stream_banks='Register-only fixtures using production-validated word counts; complete production bridge runtime behavior remains separate.',
    official_cmake_ir_header_preservation=True,
    official_cmake_sv_difference='Only the input MLIR filename in source-location comments.',
    source_executable_archive=str(archive), source_executable_archive_sha256=sha(archive),
    production_widget_binding_complete=False, compiler_main_fpga_selection_complete=False,
    platform_cdc_complete=False, vitis_whole_compile_supported=False, full_matrix_complete=False,
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'combined-verification.json').write_text(json.dumps(result, indent=2)+'\n')
for row in files: assert sha(row['snapshot']) == row['sha256'], row['snapshot']
(w/'combined-archive-validation.json').write_text(json.dumps(dict(passed=True,
    archive=str(archive), archive_sha256=sha(archive), snapshots=len(files)), indent=2)+'\n')
print('Combined routing/engine verification: all three geometries,', coverage,
      ';', len(files), 'archived source/test/binary snapshots validated', flush=True)

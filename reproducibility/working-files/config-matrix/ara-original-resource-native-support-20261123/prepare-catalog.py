from pathlib import Path
import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as ET

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
home = base / 'ara-comments-preserved-20261123'
src = root / 'sims/firesim/sim/goldengate-circt'
load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


bundleproof = home / 'bundle-verification.json'
bundle = load(bundleproof)
assert bundle['status'] == 'prepared_exact_original_dual_profile_bundle_preserving_source_pragmas'
assert digest(bundle['bundle']) == bundle['bundle_sha256']
frontendproof = home / 'frontend-build.json'
frontend = load(frontendproof)
assert frontend['status'] == 'built_isolated_complete_original_Ara_resource_frontend'
assert digest(frontend['frontend']) == frontend['frontend_sha256']
pins = {str(p): digest(p) for p in [Path(__file__), bundleproof, Path(bundle['bundle']), frontendproof,
                                  src / 'tools/verilator_dependencies.py']}
profiles = {}
for filename, mode in [('source-verification.json', 'verilator'),
                       ('physical-source-v2-verification.json', 'physical')]:
    path = home / filename
    proof = load(path)
    if mode == 'physical':
        assert proof['status'] == 'passed_both_physical_final_original_comment_preserving_Ara_source_profiles_v2'
    assert all(digest(p) == sha for p, sha in proof['input_sha256'].items())
    pins[str(path)] = digest(path)
    for case in proof['cases']:
        if case['source_profile'] != mode:
            continue
        assert case['status'] == 'passed_original_comment_preserving_source_and_dependency_analysis'
        assert case['returncode'] == 0 and not case['error_lines']
        assert case['analysis']['all_event_clocks_proven']
        assert not case['analysis']['outputs_with_undriven_roots']
        directory = home / (case['selection'] + ('-v2' if mode == 'physical' else ''))
        for name, field in [('source.xml', 'xml_sha256'), ('extraction.json', 'extraction_sha256'),
                            ('elaboration.log', 'log_sha256')]:
            assert digest(directory / name) == case[field]
            pins[str(directory / name)] = case[field]
        profiles[(case['selection'].split('-')[0], mode)] = (case, directory)
assert set(profiles) == {(n, m) for n in ['two', 'four'] for m in ['physical', 'verilator']}
records = []
summaries = []
for lanes in ['two', 'four']:
    variants = []
    for mode in ['physical', 'verilator']:
        case, directory = profiles[(lanes, mode)]
        raw = load(directory / 'extraction.json')
        ports = []
        for port in case['analysis']['ports']:
            dtype = ET.fromstring(raw['types'][port['dtype_id']])
            assert dtype.tag == 'basicdtype' and dtype.get('name') == 'logic'
            assert dtype.get('signed') != 'true'
            width = abs(int(dtype.get('left', '0')) - int(dtype.get('right', '0'))) + 1
            ports.append(dict(name=port['name'], direction=port['dir'],
                              type='Clock' if port['name'] == 'clk_i' else 'UInt', width=width))
        variants.append(dict(source_profile=mode, parameters=case['original_parameters'], ports=ports,
                             dependencies=case['analysis']['output_dependencies'],
                             clock_gate_proofs=sum(len(i['glitch_free_clock_gate_proofs'])
                                                   for i in case['analysis']['clock_provenance_iterations'])))
    a, b = variants
    assert a['ports'] == b['ports'] and a['parameters'] == b['parameters']
    inputs = {p['name'] for p in a['ports'] if p['direction'] == 'input'}
    outputs = []
    for port in a['ports']:
        if port['direction'] != 'output':
            continue
        dependencies = sorted(set(a['dependencies'][port['name']]) | set(b['dependencies'][port['name']]))
        assert set(dependencies) <= inputs and not {'clk_i', 'rst_ni'} & set(dependencies)
        outputs.append(dict(port=port['name'], ranges=[dict(lo=0, width=port['width'], inputs=dependencies)]))
    records.append(dict(defname='AraBlackbox', source_sha256=bundle['bundle_sha256'], ports=a['ports'],
                        parameters=[dict(name=n, value=v, firrtl_type='ui32')
                                    for n, v in sorted(a['parameters'].items())], outputs=outputs))
    summaries.append(dict(variant=lanes, profiles=variants))

header = src / 'include/goldengate/KnownExternalModuleDependencies.h'
cpp = src / 'lib/Analysis/ExternalModuleDependencies.cpp'
before = {}
for p in [header, cpp]:
    relative = p.relative_to(src)
    archive = out / 'source-before' / relative
    archive.parent.mkdir(parents=True, exist_ok=True)
    assert not archive.exists()
    shutil.copyfile(p, archive)
    before[str(relative)] = digest(p)
(out / 'source-before.json').write_text(json.dumps(before, indent=2) + '\n')
text = header.read_text()
match = re.search(r'R"ggjson\((.*?)\)ggjson"', text, re.S)
assert match
catalog = json.loads(match[1])
previous = [r for r in catalog['modules'] if r['defname'] == 'AraBlackbox']
assert len(previous) == 2 and all(r['source_sha256'] == 'c00d92df4a092cbbbea537f6a282e7fef8cf8638b8b2cb5bd9e5aecfdc4b14ed' for r in previous)
kept = [r for r in catalog['modules'] if r['defname'] != 'AraBlackbox']
catalog['modules'] = kept + records
newtext = text[:match.start(1)] + '\n' + json.dumps(catalog, indent=2) + '\n' + text[match.end(1):]
assert all(digest(p) == sha for p, sha in pins.items())
assert digest(header) == before[str(header.relative_to(src))]
header.write_text(newtext)
assert digest(cpp) == before[str(cpp.relative_to(src))]
(out / 'Ara-dependency-contracts.json').write_text(json.dumps(dict(schema=1, modules=records), indent=2) + '\n')
record = dict(status='installed_exact_source_Ara_catalog_two_complete_parameter_signatures',
              input_sha256=pins, source_bundle_sha256=bundle['bundle_sha256'],
              source_profile_summaries=summaries,
              contract_sha256=digest(out / 'Ara-dependency-contracts.json'),
              updated_sources={str(p): digest(p) for p in [header, cpp]},
              unchanged_other_catalog_records=len(kept),
              source_pragmas_preserved=True,
              scope='Replace only the two prototype Ara source contracts with exact pragma-preserving source identities and the conservative union of both actual original source profiles. All ports, parameters and clock cuts are validated against complete flattened source XML. Existing non-Ara records and selector unchanged. Native/SDK/RTL/runtime/platform-option tests remain separately required.',
              full_matrix_complete=False)
(out / 'catalog-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], bundle['bundle_sha256'], flush=True)

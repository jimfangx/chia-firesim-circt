from pathlib import Path
import hashlib
import json

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
hashes = {}


def digest(path):
    path = str(Path(path).resolve())
    if path not in hashes:
        h = hashlib.sha256()
        with Path(path).open('rb') as stream:
            for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
                h.update(block)
        hashes[path] = h.hexdigest()
    return hashes[path]


proofs = {}


def proof(relative, expected):
    path = base / relative
    data = load(path)
    assert data['status'] == expected, (relative, data['status'])
    digest(path)
    for p, sha in data.get('input_sha256', {}).items():
        assert digest(p) == sha, (relative, p)
    proofs[relative] = dict(sha256=digest(path), status=expected)
    return data


support = base / 'ara-original-resource-native-support-20261123'
native = base / 'ara-original-resource-F2-baselines-20261123'
compiler = load(support / 'compiler.json')
assert digest(compiler['path']) == compiler['sha256'] == 'e99cc14134d7e0c890e545ac71e538a1eb37dda4d3da45a7365a8c0768fa76f6'
build = load(compiler['source_build_receipt'])
assert digest(compiler['source_build_receipt']) == compiler['source_build_receipt_sha256']
assert build['returncode'] == 0 and build['inputs_unchanged'] and build['protected_preserved']
for name, sha in build['source_sha256'].items():
    assert digest(support / 'source-after' / name) == sha
    # Documentation and new resource packaging tools were added after the
    # native build. Every compiled native source remains exactly that build.
    p = Path(name)
    if p.suffix in ['.cpp', '.h', '.td'] or p.name == 'CMakeLists.txt':
        assert digest(root / 'sims/firesim/sim/goldengate-circt' / name) == sha
for p, sha in build['protected_sha256'].items():
    assert digest(p) == sha

frontend = proof('ara-comments-preserved-20261123/frontend-build.json',
                 'built_isolated_complete_original_Ara_resource_frontend')
assert digest(frontend['frontend']) == frontend['frontend_sha256']
assert frontend['byte_identical_classes'] == 47752 and frontend['byte_identical_other_resources'] == 8771
catalog = proof('ara-original-resource-native-support-20261123/catalog-verification.json',
                'installed_exact_source_Ara_catalog_two_complete_parameter_signatures')
for p, sha in catalog['updated_sources'].items():
    assert digest(p) == sha
assert catalog['source_pragmas_preserved']
hardware = proof('ara-original-resource-F2-baselines-20261123/fidelity-verification.json',
                 'passed_all_four_original_Ara_hardware_and_exact_resource_only_annotation_preservation')
assert len(hardware['cases']) == 4
assert all(c['exact_resource_replacements'] == 1 for c in hardware['cases'])
proof('ara-original-resource-native-support-20261123/focused-verification.json',
      'passed_Ara_catalog_and_conservative_source_dependency_regressions')
proof('ara-canonical-resource-reproduction-audit-20261123/verification.json',
      'passed_canonical_Ara_resource_reproduction_and_source_identity_rejection_controls')
controls = proof('ara-native-FAME-contract-controls-20261123/verification.json',
                 'passed_both_original_Ara_native_FAME_boundaries_and_six_source_parameter_port_rejections')
assert len(controls['cases']) == 8
assert sum(c['RTL_emitted'] for c in controls['cases']) == 2
initial = proof('ara-original-resource-F2-baselines-20261123/product-verification.json',
                'failed_full_Ara_synthesis_RTL_consumer')
assert len(initial['cases']) == 4
sdkpath = native / 'sdk/verification.json'
sdk = load(sdkpath)
assert sdk['status'] == 'passed' and sdk['verified_rows'] == 4 and sdk['selection_complete']
digest(sdkpath)
rows = []
for path in sorted(native.glob('rows/*/result.json')):
    row = load(path)
    assert row['status'] == 'compiled' and row['returncode'] == 0 and row['platform'] == 'f2'
    assert row['compiler_sha256'] == compiler['sha256'] == digest(row['command'][0])
    assert row['frontend_sha256'] == frontend['frontend_sha256']
    assert '--blackbox-contracts' not in row['command'], 'Real target must exercise automatic catalogue'
    digest(path)
    for name, sha in row['inputs'].items():
        assert digest(Path(row['input_dir']) / name) == sha
    for name, sha in row['products'].items():
        assert digest(path.parent / 'candidate' / name) == sha
    sdkrowpath = native / 'sdk' / row['row_id'] / 'result.json'
    sdkrow = load(sdkrowpath)
    assert sdkrow['returncode'] == 0 and sdkrow['compiler_receipt_sha256'] == digest(path)
    digest(sdkrowpath)
    for p, sha in sdkrow['input_sha256'].items():
        assert digest(p) == sha
    resourcepath = native / 'audits' / row['row_id'] / 'resources.json'
    resources = load(resourcepath)
    assert resources['status'] == 'passed' and not resources['errors']
    assert resources['required_files']['AraBlackbox.sv']['sha256'] == catalog['source_bundle_sha256']
    digest(resourcepath)
    for p, sha in resources['input_sha256'].items():
        assert digest(p) == sha
    rows.append(dict(target=row['target'], row_id=row['row_id'], platform='f2',
                     native_receipt_sha256=digest(path), SDK_receipt_sha256=digest(sdkrowpath),
                     resource_audit_sha256=digest(resourcepath)))
assert len(rows) == 4 and {r['target'] for r in rows} == {c['target'] for c in hardware['cases']}
digest(Path(__file__))
record = dict(status='passed_independent_all_four_original_Ara_F2_native_SDK_resource_and_source_fidelity_audit',
              compiler_sha256=compiler['sha256'], frontend_sha256=frontend['frontend_sha256'],
              source_bundle_sha256=catalog['source_bundle_sha256'], proofs=proofs,
              input_sha256=hashes, rows=rows,
              scope='Four actual original2/4lane Rocket/Shuttle Ara F2 native cells: all original hardware and annotation preservation, exact original pragma-preserving source bound through automatic catalogue, actual SDK/header/constructor/memory-origin checks, all retained original resource bytes, both source-profile dependency proofs, canonical resource reproduction and native FAME source/parameter/port controls. Initial raw RTL consumer failure is retained as a failure. Full source-profile RTL consumer job6690 is separate and pending; no consumer success, metasim/runtime equivalence, other platforms/options, bitstream/FPGA or whole-matrix completion inferred.',
              full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(hashes), 'artifacts', flush=True)

from pathlib import Path
import hashlib
import json

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
reproduction = base / 'tacit-canonical-frontend-reproduction-20261123'
tested = base / 'tacit-shuttle-context-relative-20261123/fixed'
proof = load(reproduction / 'frontend-build.json')
assert proof['status'] == 'built_isolated_canonical_Shuttle_trace_context_frontend'
assert proof['changed_entries'] == ['shuttle/exu/ShuttleCore.class']
assert all(D(p) == sha for p, sha in proof['input_sha256'].items())
reference = load(tested / 'frontend-build.json')
assert proof['frontend_sha256'] == reference['frontend_sha256'] == D(proof['frontend']) == D(reference['frontend'])
repair = base / 'tacit-shuttle-context-canonical-20261123/verification.json'
canonical = load(repair)
assert canonical['status'] == 'canonical_Shuttle_trace_context_source_byte_identical_to_tested_repair'
assert D(canonical['original_path']) == D(canonical['tested_immutable_source']) == canonical['source_after_sha256']
assert D(canonical['source_before_archive']) == canonical['source_before_archive_sha256'] == canonical['original_sha256']
assert D(canonical['parent_product_audit']) == canonical['parent_product_audit_sha256']
parent = load(base / 'ara-comments-preserved-20261123/inventory.json')
child = load(reproduction / 'inventory.json')
for field in ['targets', 'platforms', 'axes', 'planned_rows', 'source_specific_adaptations']:
    assert parent[field] == child[field], field
protected = {root / '.classpath_cache/firechip.jar': '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',
             root / '.local/goldengate-circt-tests/goldengate-print-binding-test': '840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(D(p) == sha for p, sha in protected.items())
pins = {str(p): D(p) for p in [Path(__file__), reproduction / 'frontend-build.json', reproduction / 'build-result.json',
                              reproduction / 'inventory.json', tested / 'frontend-build.json', repair,
                              Path(proof['frontend']), Path(reference['frontend']), *protected]}
record = dict(status='passed_canonical_Tacit_frontend_exact_tested_JAR_reproduction_and_all_inventory_retention',
              input_sha256=pins, frontend_sha256=proof['frontend_sha256'], retained_target_records=len(child['targets']),
              retained_platforms=len(child['platforms']), protected_artifacts_preserved=True,
              scope='Canonical public source builder reproduces byte-for-byte the exact isolated frontend already tested on original TacitShuttle F2/Vitis with full hardware/annotation preservation, actual native/SDK/resources/full RTL consumers. Canonical Core source matches tested source; original source archived. All237target records, recipes, platforms and axes retained. No new matrix cells or broader option/platform/runtime passes inferred.',
              full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], flush=True)

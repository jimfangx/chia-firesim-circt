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


def proof(relative, status):
    path = base / relative
    data = load(path)
    assert data['status'] == status, (relative, data['status'])
    digest(path)
    for p, sha in data.get('input_sha256', {}).items():
        assert digest(p) == sha, (relative, p)
    proofs[relative] = dict(status=status, sha256=digest(path))
    return data


hardware = proof('tacit-shuttle-context-native-20261123/fidelity-verification.json',
                 'passed_all_three_original_targets_with_only_two_TacitShuttle_ASID_context_connects')
assert len(hardware['cases']) == 3
assert sum(c['added_direct_ASID_context_connections'] for c in hardware['cases']) == 2
assert {c['target']: c['original_module_definitions'] for c in hardware['cases']} == {
    'chipyard.TacitRocketConfig': 1468, 'chipyard.TacitShuttleConfig': 1518, 'chipyard.ShuttleConfig': 1416}
before = proof('tacit-shuttle-context-native-20261123/before-verification.json',
               'reproduced_current_compiler_original_TacitShuttle_missing_trace_context_failure')
assert 'io_trace_core_ingress_ctx' in before['native_diagnostic'] and 'not fully initialized' in before['native_diagnostic']
classproof = proof('tacit-shuttle-context-relative-20261123/class-parity/verification.json',
                   'passed_original_source_JAR_identity_except_two_JVM_debug_line_tables')
assert classproof['byte_identical_JAR_entries'] == 56523
assert len(classproof['changes']) == 1 and len(classproof['changes'][0]['differing_debug_line_tables']) == 2
products = proof('tacit-shuttle-context-native-20261123/product-verification.json',
                 'passed_both_repaired_TacitShuttle_F2_Vitis_native_SDK_resources_full_RTL_consumers')
assert {c['platform'] for c in products['cases']} == {'f2', 'vitis'}
assert all(c['status'] == 'passed' and c['returncode'] == 0 and c['SDK_status'] == 'passed'
           and not c['error_lines'] for c in products['cases'])
reproduction = proof('tacit-context-reproduction-audit-20261123/verification.json',
                     'passed_canonical_Tacit_frontend_exact_tested_JAR_reproduction_and_all_inventory_retention')
assert reproduction['retained_target_records'] == 237 and reproduction['retained_platforms'] == 10
canonicalpath = base / 'tacit-shuttle-context-canonical-20261123/verification.json'
canonical = load(canonicalpath)
assert canonical['status'] == 'canonical_Shuttle_trace_context_source_byte_identical_to_tested_repair'
assert digest(canonical['source_before_archive']) == canonical['original_sha256'] == canonical['source_before_archive_sha256']
assert digest(canonical['original_path']) == canonical['source_after_sha256'] == digest(canonical['tested_immutable_source'])
digest(canonicalpath)
oldsource = base / 'tacit-shuttle-context-source-20261123/source-change.json'
sourcechange = load(oldsource)
for p, sha in sourcechange['input_sha256'].items():
    if str(Path(p).resolve()) == canonical['original_path']:
        assert sha == canonical['original_sha256']
    else:
        assert digest(p) == sha
digest(oldsource)
native = base / 'tacit-shuttle-context-native-20261123'
rows = []
for path in sorted((native / 'fixed').glob('rows/*/result.json')):
    row = load(path)
    assert row['status'] == 'compiled' and row['returncode'] == 0 and row['target'] == 'chipyard.TacitShuttleConfig'
    assert digest(row['command'][0]) == row['compiler_sha256'] == before['compiler_sha256']
    assert row['frontend_sha256'] == reproduction['frontend_sha256']
    digest(path)
    for name, sha in row['inputs'].items():
        assert digest(Path(row['input_dir']) / name) == sha
    for name, sha in row['products'].items():
        assert digest(path.parent / 'candidate' / name) == sha
    sdkpath = native / 'fixed/sdk' / row['row_id'] / 'result.json'
    sdk = load(sdkpath)
    assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(path)
    digest(sdkpath)
    for p, sha in sdk['input_sha256'].items():
        assert digest(p) == sha
    resourcepath = native / 'audits' / row['platform'] / 'resource-verification.json'
    resource = load(resourcepath)
    assert resource['status'] == 'passed' and not resource['errors']
    digest(resourcepath)
    for p, sha in resource['input_sha256'].items():
        assert digest(p) == sha
    payloadpath = resourcepath.parent / 'payload/FireSim-generated.resource-payload.json'
    payload = load(payloadpath)
    assert payload['status'] == 'staged_audited_resource_payload'
    digest(payloadpath)
    for name, sha in payload['outputs'].items():
        assert digest(payloadpath.parent / name) == sha
    consumer = next(c for c in products['cases'] if c['platform'] == row['platform'])
    logfile = resourcepath.parent / 'full-synthesis-lint.log'
    assert digest(logfile) == consumer['log_sha256']
    assert '--top-module' in consumer['command'] and 'FPGATop' in consumer['command'] and '-DSYNTHESIS' in consumer['command']
    assert not any(arg.startswith('-Wno-') and arg != '-Wno-fatal' for arg in consumer['command'])
    rows.append(dict(target=row['target'], platform=row['platform'], native_receipt_sha256=digest(path),
                     SDK_receipt_sha256=digest(sdkpath), full_RTL_consumer_returncode=0))
assert len(rows) == 2
digest(Path(__file__))
record = dict(status='passed_independent_original_TacitShuttle_F2_Vitis_source_repair_native_SDK_resources_full_RTL_audit',
              input_sha256=hashes, proofs=proofs, rows=rows, compiler_sha256=before['compiler_sha256'],
              frontend_sha256=reproduction['frontend_sha256'],
              historical_source_resolution={canonical['original_path']: dict(expected_original_sha256=canonical['original_sha256'],
                                                                           exact_before_archive=canonical['source_before_archive'])},
              scope='Two original TacitShuttle F2/Vitis cells recovered by exactly missing direct CSR-ASID trace-context wiring. Original current compiler rejects before; all1518existing hardware definitions and annotations preserved, two source connects added, ordinaryShuttle1416/TacitRocket1468unchanged. Source/JAR executable identity and explicit two JVM debug line table differences proved. Canonical source matches tested fixed source, and public isolated builder reproduces exact tested JAR with all237target records retained. Actual native/SDK/resources/full synthesis FPGATop consumers passed. No remaining platforms/options, runtime/bitstream/FPGA or wholematrix completion claim.',
              full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(hashes), 'artifacts', flush=True)

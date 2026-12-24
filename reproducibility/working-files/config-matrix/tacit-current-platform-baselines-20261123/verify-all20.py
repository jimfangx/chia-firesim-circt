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


products = load(out / 'product-verification.json')
assert products['status'] == 'passed_all20_original_Tacit_baselines_native_SDK_resources_full_RTL_consumers'
assert products['verified_cells'] == 20 and len(products['new_cases']) == 18
assert all(digest(p) == sha for p, sha in products['input_sha256'].items())
digest(out / 'product-verification.json')
parentpath = base / 'tacit-current-F2-Vitis-final-audit-20261123/verification.json'
parent = load(parentpath)
assert parent['status'] == 'passed_independent_original_TacitShuttle_F2_Vitis_source_repair_native_SDK_resources_full_RTL_audit'
assert all(digest(p) == sha for p, sha in parent['input_sha256'].items())
digest(parentpath)
manifestpath = base / 'tacit-canonical-frontend-reproduction-20261123/inventory.json'
manifest = load(manifestpath)
assert digest(manifest['frontend']) == manifest['frontend_sha256'] == products['frontend_sha256'] == parent['frontend_sha256']
digest(manifestpath)
baseline = {name: values[0] for name, values in manifest['axes'].items()}
actual = {(c['target'], c['platform']) for c in products['inherited_cells']}
assert actual == {('chipyard.TacitShuttleConfig', 'f2'), ('chipyard.TacitShuttleConfig', 'vitis')}
rows = []
for case in products['new_cases']:
    assert case['status'] == 'passed' and case['returncode'] == 0 and not case['error_lines']
    name = 'rocket' if case['target'] == 'chipyard.TacitRocketConfig' else 'shuttle-other8'
    directory = out / name
    receipt = directory / 'rows' / case['row_id'] / 'result.json'
    row = load(receipt)
    assert row['target'] == case['target'] and row['platform'] == case['platform']
    assert row['status'] == 'compiled' and row['returncode'] == 0 and row['settings'] == baseline
    assert row['frontend_sha256'] == products['frontend_sha256']
    assert row['compiler_sha256'] == products['compiler_sha256'] == parent['compiler_sha256'] == digest(row['command'][0])
    key = (row['target'], row['platform'])
    assert key not in actual
    actual.add(key)
    digest(receipt)
    source, candidate = Path(row['input_dir']), receipt.parent / 'candidate'
    for name, sha in row['inputs'].items():
        assert digest(source / name) == sha
    for name, sha in row['products'].items():
        assert digest(candidate / name) == sha
    sdkpath = directory / 'sdk' / row['row_id'] / 'result.json'
    sdk = load(sdkpath)
    assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(receipt)
    assert all(digest(p) == sha for p, sha in sdk['input_sha256'].items())
    digest(sdkpath)
    resourcepath = out / 'audits' / row['row_id'] / 'resources.json'
    resources = load(resourcepath)
    assert resources['status'] == 'passed' and not resources['errors']
    assert all(digest(p) == sha for p, sha in resources['input_sha256'].items())
    digest(resourcepath)
    payloadpath = resourcepath.parent / 'payload/FireSim-generated.resource-payload.json'
    payload = load(payloadpath)
    assert payload['status'] == 'staged_audited_resource_payload'
    for name, sha in payload['outputs'].items():
        assert digest(payloadpath.parent / name) == sha
    digest(payloadpath)
    logfile = resourcepath.parent / 'full-synthesis-lint.log'
    assert digest(logfile) == case['log_sha256']
    command = case['command']
    assert 'FPGATop' in command and '-DSYNTHESIS' in command
    assert not any(arg.startswith('-Wno-') and arg != '-Wno-fatal' for arg in command)
    assert not any('bbox-unsup' in arg or 'bbox-sys' in arg for arg in command)
    rows.append(dict(target=row['target'], platform=row['platform'], row_id=row['row_id'],
                     native_receipt_sha256=digest(receipt), SDK_receipt_sha256=digest(sdkpath),
                     resource_audit_sha256=digest(resourcepath), full_RTL_consumer_returncode=0))
expected = {(target, platform) for target in ['chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig'] for platform in manifest['platforms']}
assert actual == expected and len(actual) == 20
digest(Path(__file__))
record = dict(status='passed_independent_all20_original_Tacit_baseline_cells_ten_platforms_native_SDK_resources_full_RTL_audit',
              input_sha256=hashes, verified_cells=20, new_rows=rows, inherited_rows=parent['rows'],
              compiler_sha256=products['compiler_sha256'], frontend_sha256=products['frontend_sha256'],
              exact_cartesian_targets=2, exact_cartesian_platforms=10,
              scope='Exactly20unique original TacitRocket/TacitShuttle baseline cells x10supportedplatforms, same e99compiler/exact99140frontend. Current original missing-context failure, complete original hardware/annotation preservation, canonical one-line source repair and public source/JAR reproduction linked through prior independent audit. All20actual native/SDK/resource/full synthesisRTL consumers passed; only standard nonfatal warnings allowed, no blackbox substitutions. Two previously audited ShuttleF2/Vitis cells reused without duplicate counting. No FireSimoption axes, metasim/runtime, bitstream/FPGA or wholematrix completion inferred.',
              full_matrix_complete=False)
(out / 'all20-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(hashes), 'artifacts', flush=True)

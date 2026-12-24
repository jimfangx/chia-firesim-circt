from pathlib import Path
import collections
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


def proof(path, status):
    value = load(path)
    assert value['status'] == status, (path, value['status'])
    assert all(digest(p) == h for p, h in value['input_sha256'].items())
    digest(path)
    return value


parentpath = base / 'radiance-current-F2-final-audit-20261122/verification.json'
parent = proof(parentpath, 'passed_independent_current1cd6_Radiance_F2_original_hardware_RAM_native_SDK_resources_full_RTL_consumer_audit')
snapshotdir = base / 'radiance-other-platform-products-20261123'
snapshot = proof(snapshotdir / 'verification.json', 'passed_snapshot_Radiance_platform_native_SDK_resources_and_full_RTL_consumers')
f1dir = base / 'radiance-F1-products-20261123'
f1 = proof(f1dir / 'verification.json', 'passed_snapshot_Radiance_platform_native_SDK_resources_and_full_RTL_consumers')
assert snapshot['selected_rows'] == len(snapshot['cases']) == 7 and f1['selected_rows'] == len(f1['cases']) == 1
capacitypath = base / 'radiance-nitefury-capacity-current-source-v2-20261123/verification.json'
capacity = proof(capacitypath, 'passed_current_source_Radiance_Nitefury_capacity_rejection_and_boundary_controls')
assert capacity['decision'] == 'source_platform_unsupported'
assert capacity['unchanged_target_requested_bytes'] == 1 << 31 and capacity['original_platform_capacity_bytes'] == 1 << 30
assert capacity['source_and_native_rejections_agree'] and capacity['native_allocator_test_returncode'] == 0
native = base / 'radiance-current-other9-platform-baselines-20261122'
launch = load(native / 'launch.json')
assert launch['status'] == 'finished_pending_independent_row_audit'
assert launch['row_counts'] == {'compiled': 8, 'compile_failed': 1} and not launch['all9_actual_rows_compiled']
f2path = next((base / 'radiance-firesim-ram-native-20261122').glob('rows/*/result.json'))
f2 = load(f2path)
assert f2['status'] == 'compiled' and f2['platform'] == 'f2'
platforms = load(base / 'radiance-firesim-ram-frontend-20261122/inventory.json')['platforms']
assert len(platforms) == 10
rows = [(p, load(p)) for p in native.glob('rows/*/result.json')] + [(f2path, f2)]
assert len(rows) == 10
seen, counts, verified = set(), collections.Counter(), []
for path, row in rows:
    assert row['target'] == 'chipyard.RadianceClusterConfig' and row['platform'] not in seen
    assert row['platform'] in platforms and row['inputs'] == f2['inputs']
    assert row['compiler_sha256'] == f2['compiler_sha256'] == launch['compiler']['sha256']
    assert digest(row['command'][0]) == row['compiler_sha256']
    assert row['settings']['nic_mode'] == 'normal' and not any(v for k, v in row['settings'].items() if k != 'nic_mode')
    assert row['command'][row['command'].index('--platform-config') + 1] == platforms[row['platform']]
    seen.add(row['platform'])
    source, candidate = Path(row['input_dir']), path.parent / 'candidate'
    assert all(digest(source / n) == h for n, h in row['inputs'].items())
    digest(path)
    if row['platform'] == 'nitefury':
        assert row['status'] == 'compile_failed' and row['returncode'] == 1 and not row['timeout']
        assert row['stderr_tail'].strip() == 'goldengate-circt: LoadMem requests: LoadMem allocation exceeds physical host memory capacity'
        assert row['products'] == {}
        counts['source_platform_unsupported'] += 1
        verified.append(dict(platform=row['platform'], row_id=row['row_id'], native_receipt_sha256=digest(path),
                             original_native_status=row['status'], classification='source_platform_unsupported',
                             source_allocator_proof=str(capacitypath), counted_as_compiled=False))
        continue
    assert row['status'] == 'compiled' and row['returncode'] == 0
    assert all(digest(candidate / n) == h for n, h in row['products'].items())
    if row['platform'] != 'f2':
        directory, receipt = (f1dir, f1) if row['platform'] == 'f1' else (snapshotdir, snapshot)
        case = next(c for c in receipt['cases'] if c['row_id'] == row['row_id'])
        assert case['status'] == 'passed' and case['returncode'] == 0 and not case['error_lines']
        assert case['native_receipt_sha256'] == digest(path)
        sdkpath = directory / 'sdk' / row['row_id'] / 'result.json'
        sdk = load(sdkpath)
        assert digest(sdkpath) == case['SDK_receipt_sha256']
        assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(path)
        assert all(digest(p) == h for p, h in sdk['input_sha256'].items())
        artifacts = directory / row['row_id']
        resources = proof(artifacts / 'resource-verification.json', 'passed')
        assert len(resources['required_files']) == 167 and len(resources['header_only_resources']) == 18
        assert digest(artifacts / 'full-synthesis-lint.log') == case['log_sha256']
        assert len(case['original_FPnew_regions']) == 13
        published = artifacts / 'payload/FireSim-generated.sv'
        rules = '`verilator_config\n' + ''.join('lint_off -rule BLKANDNBLK -file ' + json.dumps(str(published)) +
            ' -lines ' + str(r['first_line']) + '-' + str(r['last_line']) + '\n' for r in case['original_FPnew_regions'])
        assert (artifacts / 'original-fpnew-rules.vlt').read_text() == rules
        assert str(artifacts / 'original-fpnew-rules.vlt') == case['command'][1]
        assert '--top-module' in case['command'] and 'FPGATop' in case['command'] and '-DSYNTHESIS' in case['command']
        assert not any(s.startswith('-Wno-') and s != '-Wno-fatal' for s in case['command'])
        digest(sdkpath)
    counts['compiled_native_SDK_resources_full_RTL'] += 1
    verified.append(dict(platform=row['platform'], row_id=row['row_id'], native_receipt_sha256=digest(path),
                         compiler_sha256=row['compiler_sha256'], original_input_products=row['inputs'],
                         native_SDK_resources_full_RTL_status='passed'))
assert seen == set(platforms) and counts == {'compiled_native_SDK_resources_full_RTL': 9, 'source_platform_unsupported': 1}
for p in [Path(__file__), native / 'launch.json', base / 'radiance-firesim-ram-frontend-20261122/inventory.json']:
    digest(p)
record = dict(status='passed_independent_original_Radiance_ten_platform_baseline_coverage_with_one_source_capacity_rejection',
    input_sha256=hashes, compiler_sha256=f2['compiler_sha256'], verified_platform_cells=10,
    successful_native_SDK_resources_full_RTL_cells=9, source_platform_rejections=1, counts=dict(counts), rows=verified,
    scope='Exact original RadianceCluster target and unchanged full input hardware across all10 supported platform baselines, frozen1cd6 compiler. Nine actual native/SDK/original167resource18header/fullFPGATop synthesisRTL consumer passes; original13FPnew diagnostic regions and loop-expansion profile retained. One original Nitefury1GiB/target2GiB source capacity rejection independently agrees with freshly compiled current original platform/FPGATop allocator and native boundary controls. Native failure receipt retained and never counted as compiled. F2 source/hardware/RAM behavior linked through prior independent proof. No new batching-compiler replay, FireSim option crossbar, runtime/boot, FPGA or wholematrix completion.',
    full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(hashes), 'artifacts', flush=True)

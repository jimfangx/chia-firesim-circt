from pathlib import Path
import hashlib
import json
import re
import resource
import subprocess
import sys

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
source = base / 'radiance-current-other9-platform-baselines-20261122'
tools = root / 'sims/firesim/sim/goldengate-circt/tools'
sys.path.insert(0, str(tools))
import publication_resources
import verify_resource_headers

load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


parentpath = base / 'radiance-current-F2-final-audit-20261122/verification.json'
parent = load(parentpath)
assert parent['status'] == 'passed_independent_current1cd6_Radiance_F2_original_hardware_RAM_native_SDK_resources_full_RTL_consumer_audit'
assert all(digest(p) == h for p, h in parent['input_sha256'].items())
profilepath = base / 'radiance-source-verilator-profile-v2-20261122/verification.json'
profile = load(profilepath)
assert profile['status'] == 'passed_same_full_Radiance_RTL_consumer_with_source_FPnew_diagnostic_profile'
assert all(digest(p) == h for p, h in profile['input_sha256'].items())
rows = [(p, load(p)) for p in sorted(source.glob('rows/*/result.json')) if load(p)['status'] == 'compiled' and load(p)['platform'] == 'f1']
assert len(rows) == 1
parentrowpath = Path(load(source / 'launch.json')['parent_native_result'])
parentrow = load(parentrowpath)
pins = {str(p): digest(p) for p in [Path(__file__), parentpath, profilepath,
                                  tools / 'publication_resources.py', tools / 'verify_resource_headers.py', tools / 'verify_blackboxes.py']}
record = dict(status='running', input_sha256=pins, cases=[], selected_rows=len(rows),
              scope='The actual original RadianceCluster F1 platform baseline, outside the previous seven-row snapshot, on frozen1cd6. Actual native/SDK/resources and complete FPGATop synthesisRTL consumers. Translate only original Vortex FPnew BLKANDNBLK rule to exact resource physical regions, retaining original source and the independently validated expansion limits. Pending platforms, latest e99 replay, options, runtime, FPGA and wholematrix remain separate.',
              full_matrix_complete=False)
receiptpath = out / 'verification.json'
assert not receiptpath.exists()


def save():
    assert all(digest(p) == sha for p, sha in pins.items())
    receiptpath.write_text(json.dumps(record, indent=2) + '\n')


save()
command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(source),
           '--output', str(out / 'sdk'), '--probe', str(base / 'lbp32/header-probe.cc')]
with (out / 'SDK.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
pins[str(primitive)] = digest(primitive)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
for path, row in rows:
    assert row['returncode'] == 0 and row['target'] == 'chipyard.RadianceClusterConfig'
    assert digest(row['command'][0]) == row['compiler_sha256']
    assert row['compiler_sha256'] == load(source / 'launch.json')['compiler']['sha256']
    assert row['inputs'] == parentrow['inputs'], 'Original audited frontend inputs changed'
    candidate, inputs = path.parent / 'candidate', Path(row['input_dir'])
    for p, h in [(candidate / n, h) for n, h in row['products'].items()] + [(inputs / n, h) for n, h in row['inputs'].items()]:
        assert digest(p) == h
        pins[str(p)] = h
    pins[str(path)] = digest(path)
    sdkpath = out / 'sdk' / row['row_id'] / 'result.json'
    sdk = load(sdkpath)
    assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(path)
    assert all(digest(p) == h for p, h in sdk['input_sha256'].items())
    pins[str(sdkpath)] = digest(sdkpath)
    directory = out / row['row_id']
    directory.mkdir(exist_ok=False)
    audit = verify_resource_headers.audit(inputs / 'FireSim.fir', inputs / 'FireSim.anno.json', candidate)
    assert audit['status'] == 'passed' and len(audit['required_files']) == 167 and len(audit['header_only_resources']) == 18
    resourcepath = directory / 'resource-verification.json'
    resourcepath.write_text(json.dumps(audit, indent=2) + '\n')
    pins[str(resourcepath)] = digest(resourcepath)
    payload = directory / 'payload'
    stage = publication_resources.stage(inputs / 'FireSim.fir', inputs / 'FireSim.anno.json', candidate, payload)
    pins.update({str(payload / n): h for n, h in stage['outputs'].items()})
    published = payload / 'FireSim-generated.sv'
    native = candidate / 'FireSim-generated.sv'
    guard = b'\n`ifndef FIRESIM\n`define FIRESIM\n`endif\n'
    regions = []
    originals = {r['resource']: r['source'] for r in profile['original_FPnew_diagnostic_regions']}
    with published.open('rb') as stream:
        b = native.read_bytes()
        assert stream.read(len(b)) == b and stream.read(len(guard)) == guard
        assert not re.search(rb'^\s*`line\b', b, re.M)
        line = (b + guard).count(b'\n') + 1
        for name in stage['verilog_units_in_publication_order']:
            b = (candidate / name).read_bytes()
            assert stream.read(len(b) + 1) == b + b'\n'
            assert not re.search(rb'^\s*`line\b', b, re.M)
            if name.startswith('fpnew_'):
                original = Path(originals[name])
                assert digest(original) == audit['required_files'][name]['sha256']
                pins[str(original)] = digest(original)
                regions.append(dict(resource=name, first_line=line, last_line=line + b.count(b'\n')))
            line += b.count(b'\n') + 1
        assert not stream.read(1)
    assert len(regions) == 13 and {r['resource'] for r in regions} == set(originals)
    config = directory / 'original-fpnew-rules.vlt'
    config.write_text('`verilator_config\n' + ''.join('lint_off -rule BLKANDNBLK -file ' + json.dumps(str(published)) + ' -lines ' + str(r['first_line']) + '-' + str(r['last_line']) + '\n' for r in regions))
    pins[str(config)] = digest(config)
    command = [str(root / '.conda-env/bin/verilator'), str(config), '--unroll-count', '1024', '--unroll-stmts', '100000',
               '--lint-only', '--timing', '--top-module', 'FPGATop', '-Wno-fatal', '-DSYNTHESIS',
               '-I' + str(payload), '-I' + str(candidate), str(published), str(primitive)]
    case = dict(row_id=row['row_id'], platform=row['platform'], status='native_SDK_resources_passed_RTL_running',
                native_receipt_sha256=digest(path), SDK_receipt_sha256=digest(sdkpath),
                required_resources=167, header_only_resources=18, original_FPnew_regions=regions, command=command)
    record['cases'].append(case)
    save()
    with (directory / 'full-synthesis-lint.log').open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    text = (directory / 'full-synthesis-lint.log').read_text()
    case.update(status='passed' if run.returncode == 0 else 'failed', returncode=run.returncode,
                log_sha256=digest(directory / 'full-synthesis-lint.log'),
                error_lines=[line for line in text.splitlines() if line.startswith('%Error')])
    save()
    print(row['platform'], case['status'], case['error_lines'], flush=True)
    if run.returncode:
        record['status'] = 'failed_actual_Radiance_platform_RTL_consumer'
        save()
        raise SystemExit(run.returncode)
record['status'] = 'passed_snapshot_Radiance_platform_native_SDK_resources_and_full_RTL_consumers'
save()

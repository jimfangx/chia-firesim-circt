from pathlib import Path
import collections
import hashlib
import json
import resource
import subprocess
import sys

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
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


launch = load(out / 'launch.json')
assert launch['all18_actual_rows_compiled']
parent = base / 'tacit-current-F2-Vitis-final-audit-20261123/verification.json'
proof = load(parent)
assert proof['status'] == 'passed_independent_original_TacitShuttle_F2_Vitis_source_repair_native_SDK_resources_full_RTL_audit'
assert all(digest(p) == sha for p, sha in proof['input_sha256'].items())
pins = {str(p): digest(p) for p in [Path(__file__), parent, out / 'launch.json',
                                  tools / 'publication_resources.py', tools / 'verify_resource_headers.py',
                                  tools / 'verify_blackboxes.py']}
record = dict(status='running', input_sha256=pins, new_cases=[],
              inherited_cells=proof['rows'], compiler_sha256=proof['compiler_sha256'],
              frontend_sha256=proof['frontend_sha256'],
              scope='All20distinct original TacitRocket/TacitShuttle baseline cells across10platforms. Inherit only the2independently audited exact same compiler/frontend ShuttleF2/Vitis cells; verify18new actual native rows, SDK/source constructors, resource bytes/package payload and full synthesisFPGATop RTL consumers. Verified archived unpublished dumps are not products and remain recoverable. Options/runtime/bitstream/FPGA/wholematrix remain separate.',
              full_matrix_complete=False)


def save():
    assert all(digest(p) == sha for p, sha in pins.items())
    (out / 'product-verification.json').write_text(json.dumps(record, indent=2) + '\n')


save()
new_rows = []
for name, expected in [('rocket', 10), ('shuttle-other8', 8)]:
    directory = out / name
    rows = sorted(directory.glob('rows/*/result.json'))
    assert len(rows) == expected and all(load(p)['status'] == 'compiled' for p in rows)
    command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(directory),
               '--output', str(directory / 'sdk'), '--probe', str(base / 'lbp32/header-probe.cc')]
    with (out / (name + '-SDK-audit.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    assert run.returncode == 0
    sdkpath = directory / 'sdk/verification.json'
    sdk = load(sdkpath)
    assert sdk['status'] == 'passed' and sdk['verified_rows'] == expected and sdk['selection_complete']
    pins[str(sdkpath)] = digest(sdkpath)
    for receipt in rows:
        new_rows.append((directory, receipt, load(receipt)))
assert len(new_rows) == 18
actual = {(r['target'], r['platform']) for d, p, r in new_rows}
actual |= {(r['target'], r['platform']) for r in proof['rows']}
manifestpath = base / 'tacit-canonical-frontend-reproduction-20261123/inventory.json'
manifest = load(manifestpath)
baseline = {axis: values[0] for axis, values in manifest['axes'].items()}
assert len(actual) == 20 and actual == {(target, platform) for target in ['chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig'] for platform in manifest['platforms']}
pins[str(manifestpath)] = digest(manifestpath)
primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
pins[str(primitive)] = digest(primitive)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
for directory, receipt, row in new_rows:
    assert row['status'] == 'compiled' and row['returncode'] == 0 and row['settings'] == baseline
    assert row['compiler_sha256'] == record['compiler_sha256'] == digest(row['command'][0])
    assert row['frontend_sha256'] == record['frontend_sha256']
    pins[str(receipt)] = digest(receipt)
    source = Path(row['input_dir'])
    candidate = receipt.parent / 'candidate'
    for p, sha in [(source / n, h) for n, h in row['inputs'].items()] + [(candidate / n, h) for n, h in row['products'].items()]:
        assert digest(p) == sha
        pins[str(p)] = sha
    sdkpath = directory / 'sdk' / row['row_id'] / 'result.json'
    sdk = load(sdkpath)
    assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(receipt)
    pins[str(sdkpath)] = digest(sdkpath)
    audit = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
    assert audit['status'] == 'passed', audit['errors']
    auditdir = out / 'audits' / row['row_id']
    auditdir.mkdir(parents=True, exist_ok=False)
    resourcepath = auditdir / 'resources.json'
    resourcepath.write_text(json.dumps(audit, indent=2) + '\n')
    pins[str(resourcepath)] = digest(resourcepath)
    payload = auditdir / 'payload'
    staged = publication_resources.stage(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate, payload)
    payloadpath = payload / 'FireSim-generated.resource-payload.json'
    pins[str(payloadpath)] = digest(payloadpath)
    pins.update({str(payload / n): sha for n, sha in staged['outputs'].items()})
    command = [str(root / '.conda-env/bin/verilator'), '--lint-only', '--timing', '--top-module', 'FPGATop',
               '-Wno-fatal', '-DSYNTHESIS', '-I' + str(payload), '-I' + str(candidate),
               str(payload / 'FireSim-generated.sv'), str(primitive)]
    case = dict(target=row['target'], platform=row['platform'], row_id=row['row_id'], status='running',
                native_status='compiled', SDK_status='passed', resource_status='passed',
                original_resources=len(audit['required_files']), command=command)
    record['new_cases'].append(case)
    save()
    logfile = auditdir / 'full-synthesis-lint.log'
    with logfile.open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    text = logfile.read_text()
    case.update(status='passed' if run.returncode == 0 else 'failed', returncode=run.returncode,
                log_sha256=digest(logfile), error_lines=[line for line in text.splitlines() if line.startswith('%Error')])
    save()
    print(row['target'], row['platform'], case['status'], case['error_lines'], flush=True)
    if run.returncode:
        record['status'] = 'failed_actual_Tacit_platform_full_RTL_consumer'
        save()
        raise SystemExit(run.returncode)
record['status'] = 'passed_all20_original_Tacit_baselines_native_SDK_resources_full_RTL_consumers'
record['verified_cells'] = 20
save()
print(record['status'], flush=True)

from pathlib import Path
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
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
launch = load(out / 'native-launch.json')
assert launch['both_actual_rows_compiled']
rows = sorted((out / 'fixed').glob('rows/*/result.json'))
assert len(rows) == 2 and {load(p)['platform'] for p in rows} == {'f2', 'vitis'}
pins = {str(p): D(p) for p in [Path(__file__), out / 'native-launch.json', out / 'fidelity-verification.json',
                              tools / 'publication_resources.py', tools / 'verify_resource_headers.py', tools / 'verify_blackboxes.py']}
record = dict(status='running', input_sha256=pins, cases=[],
              scope='Actual original TacitShuttle with only missing trace-context CSR-ASID wiring repaired; verify both F2/Vitis actual native inputs/products, original resources and SDK driver headers, and full synthesis FPGATop RTL consumers. Source/JAR identity and complete hardware/annotation preservation have separate linked proofs. No other platform/options, metasim runtime, bitstream/FPGA or wholematrix claim.',
              full_matrix_complete=False)


def save():
    assert all(D(p) == sha for p, sha in pins.items())
    (out / 'product-verification.json').write_text(json.dumps(record, indent=2) + '\n')


save()
command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(out / 'fixed'),
           '--output', str(out / 'fixed/sdk'), '--probe', str(base / 'lbp32/header-probe.cc')]
with (out / 'sdk.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
sdkpath = out / 'fixed/sdk/verification.json'
sdk = load(sdkpath)
assert sdk['status'] == 'passed' and sdk['verified_rows'] == 2 and sdk['selection_complete']
pins[str(sdkpath)] = D(sdkpath)
primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
pins[str(primitive)] = D(primitive)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
for receipt in rows:
    row = load(receipt)
    assert row['status'] == 'compiled' and row['returncode'] == 0
    assert D(row['command'][0]) == row['compiler_sha256'] == launch['compiler']['sha256']
    pins[str(receipt)] = D(receipt)
    source = Path(row['input_dir'])
    candidate = receipt.parent / 'candidate'
    for path, sha in [(source / n, h) for n, h in row['inputs'].items()] + [(candidate / n, h) for n, h in row['products'].items()]:
        assert D(path) == sha
        pins[str(path)] = sha
    audit = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
    assert audit['status'] == 'passed', audit['errors']
    directory = out / 'audits' / row['platform']
    directory.mkdir(parents=True, exist_ok=False)
    resourcepath = directory / 'resource-verification.json'
    resourcepath.write_text(json.dumps(audit, indent=2) + '\n')
    pins[str(resourcepath)] = D(resourcepath)
    payload = directory / 'payload'
    stage = publication_resources.stage(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate, payload)
    pins[str(payload / 'FireSim-generated.resource-payload.json')] = D(payload / 'FireSim-generated.resource-payload.json')
    pins.update({str(payload / n): h for n, h in stage['outputs'].items()})
    command = [str(root / '.conda-env/bin/verilator'), '--lint-only', '--timing', '--top-module', 'FPGATop',
               '-Wno-fatal', '-DSYNTHESIS', '-I' + str(payload), '-I' + str(candidate),
               str(payload / 'FireSim-generated.sv'), str(primitive)]
    case = dict(target=row['target'], platform=row['platform'], row_id=row['row_id'], status='running',
                original_resources=len(audit['required_files']), header_only_resources=len(audit['header_only_resources']),
                SDK_status='passed', command=command)
    record['cases'].append(case)
    save()
    logpath = directory / 'full-synthesis-lint.log'
    with logpath.open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    text = logpath.read_text()
    case.update(status='passed' if run.returncode == 0 else 'failed', returncode=run.returncode,
                log_sha256=D(logpath), error_lines=[l for l in text.splitlines() if l.startswith('%Error')])
    save()
    print(row['platform'], case['status'], case['error_lines'], flush=True)
    if run.returncode:
        record['status'] = 'failed_repaired_TacitShuttle_full_RTL_consumer'
        save()
        raise SystemExit(run.returncode)
record['status'] = 'passed_both_repaired_TacitShuttle_F2_Vitis_native_SDK_resources_full_RTL_consumers'
save()
print(record['status'], flush=True)

from pathlib import Path
import hashlib
import json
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
assert launch['all_actual_rows_compiled']
aliaspath = out / 'alias-hardware-verification.json'
alias = load(aliaspath)
assert alias['status'] == 'passed_both_original_and_current_complete_Virgo_Radiance_alias_hardware_and_annotations'
assert all(digest(p) == sha for p, sha in alias['input_sha256'].items())
parent = base / 'radiance-firesim-ram-native-20261122'
parentaudit = base / 'radiance-current-F2-final-audit-20261122/verification.json'
verified = load(parentaudit)
assert verified['status'] == 'passed_independent_current1cd6_Radiance_F2_original_hardware_RAM_native_SDK_resources_full_RTL_consumer_audit'
assert all(digest(p) == sha for p, sha in verified['input_sha256'].items())
rowpath = next(out.glob('rows/*/result.json'))
row = load(rowpath)
oldrowpath = next(parent.glob('rows/*/result.json'))
oldrow = load(oldrowpath)
assert row['status'] == 'compiled' and row['returncode'] == 0 and row['target'] == 'chipyard.VirgoConfig' and row['platform'] == 'f2'
assert digest(row['command'][0]) == row['compiler_sha256']
candidate, oldcandidate = rowpath.parent / 'candidate', oldrowpath.parent / 'candidate'
assert set(row['products']) == set(oldrow['products'])
equal_products = []
for name, sha in row['products'].items():
    assert digest(candidate / name) == sha and digest(oldcandidate / name) == oldrow['products'][name]
    if name != 'firrtl_black_box_resource_files.f':
        assert sha == oldrow['products'][name], name
        equal_products.append(name)
source = Path(row['input_dir'])
assert all(digest(source / name) == sha for name, sha in row['inputs'].items())
pins = {str(p): digest(p) for p in [Path(__file__), out / 'launch.json', aliaspath, parentaudit, rowpath, oldrowpath,
                                  tools / 'publication_resources.py', tools / 'verify_resource_headers.py', tools / 'verify_blackboxes.py']}
record = dict(status='running', input_sha256=pins, compiler_sha256=row['compiler_sha256'],
              byte_identical_original_published_products=equal_products,
              scope='Actual current VirgoF2 native input and compiler run. Complete original/current5562module12497annotation alias proofs link original Virgo to audited Radiance source repair. Actual SDK/resource audits and exact complete staged payload plus actual preprocessor identity establish that the existing full Radiance synthesisRTLconsumer proof covers this exact same RTL. No claimed fresh lint invocation, runtime, otherplatform/options, FPGA or wholematrix pass.',
              full_matrix_complete=False)


def save():
    assert all(digest(p) == sha for p, sha in pins.items())
    (out / 'product-verification.json').write_text(json.dumps(record, indent=2) + '\n')


save()
command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(out),
           '--output', str(out / 'sdk'), '--probe', str(base / 'lbp32/header-probe.cc')]
with (out / 'sdk.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
sdk = load(out / 'sdk/verification.json')
assert sdk['status'] == 'passed' and sdk['verified_rows'] == 1 and sdk['selection_complete']
pins[str(out / 'sdk/verification.json')] = digest(out / 'sdk/verification.json')
resources = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
assert resources['status'] == 'passed', resources['errors']
resourcepath = out / 'resource-verification.json'
resourcepath.write_text(json.dumps(resources, indent=2) + '\n')
pins[str(resourcepath)] = digest(resourcepath)
payload = out / 'published-resource-payload'
staged = publication_resources.stage(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate, payload)
oldpayload = parent / 'published-resource-payload'
oldstage = load(oldpayload / 'FireSim-generated.resource-payload.json')
assert staged['outputs'] == oldstage['outputs'], 'Complete staged resource payload changed'
assert staged['verilog_units_in_publication_order'] == oldstage['verilog_units_in_publication_order']
for name, sha in staged['outputs'].items():
    assert digest(payload / name) == digest(oldpayload / name) == sha
    pins[str(payload / name)] = sha
pins[str(payload / 'FireSim-generated.resource-payload.json')] = digest(payload / 'FireSim-generated.resource-payload.json')
primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
pins[str(primitive)] = digest(primitive)
preprocessed = []
commands = []
for name, directory, native in [('audited-Radiance', oldpayload, oldcandidate), ('current-Virgo', payload, candidate)]:
    command = [str(root / '.conda-env/bin/verilator'), '-E', '-P', '--pp-comments', '-DSYNTHESIS',
               '-I' + str(directory), '-I' + str(native), str(directory / 'FireSim-generated.sv'), str(primitive)]
    output = out / (name + '-full-synthesis-preprocessed.sv')
    with output.open('w') as stdout, (out / (name + '-preprocess.log')).open('w') as stderr:
        run = subprocess.run(command, cwd=root, stdout=stdout, stderr=stderr)
    assert run.returncode == 0
    preprocessed.append(digest(output))
    pins[str(output)] = digest(output)
    commands.append(command)
assert preprocessed[0] == preprocessed[1], 'Preprocessing depends on changed file/include paths'
profilepath = base / 'radiance-source-verilator-profile-v2-20261122/verification.json'
profile = load(profilepath)
assert profile['status'] == 'passed_same_full_Radiance_RTL_consumer_with_source_FPnew_diagnostic_profile' and profile['returncode'] == 0
assert all(digest(p) == sha for p, sha in profile['input_sha256'].items())
pins[str(profilepath)] = digest(profilepath)
record.update(status='passed_current_Virgo_F2_native_SDK_resources_and_exact_full_RTL_consumer_artifact_identity',
              SDK_verified_rows=1, original_required_resources=len(resources['required_files']),
              header_only_resources=len(resources['header_only_resources']),
              complete_published_payloads_byte_identical=True,
              actual_full_preprocessing_commands=commands, complete_preprocessed_SV_sha256=preprocessed[0],
              referenced_actual_full_RTL_consumer=str(profilepath), referenced_consumer_returncode=0,
              proof_reuse='Same complete native RTL, all resource/header/CPP payload bytes and ordered units, actual byte-identical synthesis preprocessing for both fullFPGATop units including BUFGCE. Existing exact source-profile consumer proof reused; no new lint run claimed.')
save()
print(record['status'], len(equal_products), 'identical native products', flush=True)

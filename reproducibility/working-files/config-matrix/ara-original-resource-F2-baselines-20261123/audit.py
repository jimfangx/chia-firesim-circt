from pathlib import Path
import collections
import hashlib
import json
import re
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
assert launch['all_four_compiled']
fidelity = load(out / 'fidelity-verification.json')
assert fidelity['status'] == 'passed_all_four_original_Ara_hardware_and_exact_resource_only_annotation_preservation'
rows = sorted(out.glob('rows/*/result.json'))
assert len(rows) == 4
sourceprofile = base / 'ara-comments-preserved-20261123/analysis-profile-v2-verification.json'
source = load(sourceprofile)
pins = {str(p): digest(p) for p in [Path(__file__), out / 'launch.json',
                                  out / 'fidelity-verification.json', sourceprofile,
                                  tools / 'publication_resources.py', tools / 'verify_resource_headers.py',
                                  tools / 'verify_blackboxes.py']}
record = dict(status='running', input_sha256=pins, cases=[],
              compiler_sha256=launch['compiler']['sha256'],
              scope='Four original Ara targets on F2 with the final complete original pragma-preserving source. Verify native products and inputs, actual SDK headers/bridge constructor retention, original resource bytes, staged package order and full FPGATop synthesis RTL consumers in both original physical and VERILATOR profiles. Only the original13disabled unsupported SVA syntax lines receive exact physical-line analysis waivers. No bitstream, FPGA, runtime equivalence, other platform/options or full matrix claim.',
              full_matrix_complete=False)


def save():
    assert all(digest(p) == sha for p, sha in pins.items())
    (out / 'product-verification.json').write_text(json.dumps(record, indent=2) + '\n')


save()
for receipt in rows:
    row = load(receipt)
    assert row['status'] == 'compiled' and row['returncode'] == 0
    assert row['platform'] == 'f2'
    assert row['compiler_sha256'] == digest(row['command'][0]) == record['compiler_sha256']
    candidate = receipt.parent / 'candidate'
    inputs = Path(row['input_dir'])
    pins[str(receipt)] = digest(receipt)
    for name, sha in row['inputs'].items():
        assert digest(inputs / name) == sha
        pins[str(inputs / name)] = sha
    for name, sha in row['products'].items():
        assert digest(candidate / name) == sha
        pins[str(candidate / name)] = sha
    audit = verify_resource_headers.audit(inputs / 'FireSim.fir', inputs / 'FireSim.anno.json', candidate)
    assert audit['status'] == 'passed', audit['errors']
    assert 'AraBlackbox.sv' in audit['required_files']
    directory = out / 'audits' / row['row_id']
    directory.mkdir(parents=True, exist_ok=False)
    (directory / 'resources.json').write_text(json.dumps(audit, indent=2) + '\n')
    pins[str(directory / 'resources.json')] = digest(directory / 'resources.json')
    record['cases'].append(dict(target=row['target'], row_id=row['row_id'], directory=str(directory),
                                required_resources=len(audit['required_files']),
                                header_only_resources=len(audit['header_only_resources']),
                                native_resource_status='passed', consumers=[]))
    save()

command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(out),
           '--output', str(out / 'sdk'), '--probe', str(base / 'lbp32/header-probe.cc')]
with (out / 'sdk.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
sdk = load(out / 'sdk/verification.json')
assert sdk['status'] == 'passed' and sdk['verified_rows'] == 4
pins[str(out / 'sdk/verification.json')] = digest(out / 'sdk/verification.json')
for case in record['cases']:
    sdkpath = out / 'sdk' / case['row_id'] / 'result.json'
    sdkrow = load(sdkpath)
    assert sdkrow['returncode'] == 0
    pins[str(sdkpath)] = digest(sdkpath)
    case['SDK_status'] = 'passed'
save()
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
pins[str(primitive)] = digest(primitive)
for case in record['cases']:
    receipt = out / 'rows' / case['row_id'] / 'result.json'
    row = load(receipt)
    candidate = receipt.parent / 'candidate'
    inputs = Path(row['input_dir'])
    directory = Path(case['directory'])
    payload = directory / 'payload'
    staged = publication_resources.stage(inputs / 'FireSim.fir', inputs / 'FireSim.anno.json', candidate, payload)
    published = payload / 'FireSim-generated.sv'
    native = candidate / 'FireSim-generated.sv'
    pins[str(payload / 'FireSim-generated.resource-payload.json')] = digest(payload / 'FireSim-generated.resource-payload.json')
    pins.update({str(payload / name): sha for name, sha in staged['outputs'].items()})
    guard = b'\n`ifndef FIRESIM\n`define FIRESIM\n`endif\n'
    regions = []
    with published.open('rb') as stream:
        initial = native.read_bytes()
        assert stream.read(len(initial)) == initial
        assert stream.read(len(guard)) == guard
        line = (initial + guard).count(b'\n') + 1
        assert not re.search(rb'^\s*`line\b', initial, re.M)
        for name in staged['verilog_units_in_publication_order']:
            content = (candidate / name).read_bytes()
            assert not re.search(rb'^\s*`line\b', content, re.M)
            assert stream.read(len(content) + 1) == content + b'\n'
            if name == 'AraBlackbox.sv':
                text = content.decode()
                masked = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',
                                lambda m: ''.join('\n' if c == '\n' else ' ' for c in m[0]), text, flags=re.S)
                for number, statement in enumerate(masked.split('\n'), 1):
                    clean = ' '.join(statement.split())
                    if (re.fullmatch(r'default disable iff \([!~]rst_ni\);', clean)
                            or clean == 'assert property (@(posedge clk_i) rsp_i.gnt |-> ##[1:$] rsp_i.valid)'):
                        regions.append(dict(original_line=number, published_line=line + number - 1,
                                            exact_statement=text.split('\n')[number - 1]))
            line += content.count(b'\n') + 1
        assert not stream.read(1)
    assert len(regions) == 13
    config = directory / 'physical-original-SVA.vlt'
    config.write_text('`verilator_config\n' + ''.join('lint_off -rule UNSUPPORTED -file '
                      + json.dumps(str(published)) + ' -lines ' + str(r['published_line']) + '\n' for r in regions))
    pins[str(config)] = digest(config)
    case['physical_original_SVA_regions'] = regions
    save()
    for mode in ['verilator', 'physical']:
        command = [str(root / '.conda-env/bin/verilator'), *([str(config)] if mode == 'physical' else []),
                   '--lint-only', '--no-assert', '--no-timing', '--unroll-count', '1024',
                   '--unroll-stmts', '100000', '--top-module', 'FPGATop', '-Wno-fatal',
                   '-DSYNTHESIS', *(['-UVERILATOR'] if mode == 'physical' else []),
                   '-I' + str(payload), '-I' + str(candidate), str(published), str(primitive)]
        consumer = dict(source_profile=mode, command=command, status='running')
        case['consumers'].append(consumer)
        save()
        logpath = directory / (mode + '-full-synthesis-lint.log')
        with logpath.open('w') as log:
            run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
        text = logpath.read_text()
        consumer.update(status='passed' if run.returncode == 0 else 'failed', returncode=run.returncode,
                        log_sha256=digest(logpath), error_lines=[l for l in text.splitlines() if l.startswith('%Error')],
                        warning_categories=dict(collections.Counter(re.findall(r'%Warning-([A-Z0-9_]+)', text))))
        print(case['target'], mode, consumer['status'], consumer['error_lines'], flush=True)
        if run.returncode:
            record['status'] = 'failed_full_Ara_synthesis_RTL_consumer'
            save()
            raise SystemExit(run.returncode)
        save()
record['status'] = 'passed_all_four_original_Ara_F2_native_SDK_resources_both_full_synthesis_RTL_consumers'
save()
print(record['status'], flush=True)

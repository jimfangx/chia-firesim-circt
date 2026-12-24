from pathlib import Path
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
support = base / 'ara-original-resource-native-support-20261123'
contracts = load(support / 'Ara-dependency-contracts.json')['modules']
source = base / 'ara-comments-preserved-20261123/AraBlackbox.complete-original.sv'
tool = out / 'emit-fame-catalogue-probe'
build = load(out / 'catalogue-probe-build.json')
assert D(tool) == build['binary_sha256']
compiler = load(support / 'compiler.json')
assert D(compiler['path']) == compiler['sha256']
assert D(root / '.local/goldengate-circt-tests/goldengate-circt') == compiler['sha256']
pins = {str(p): D(p) for p in [Path(__file__), source, tool, out / 'catalogue-probe-build.json',
                              out / 'emit-fame-catalogue-probe.cpp', support / 'Ara-dependency-contracts.json',
                              support / 'compiler.json']}
record = dict(status='running', input_sha256=pins, cases=[],
              scope='Actual current native automatic source-bound catalogue and FAME model-graph APIs, using both original68port/sevenparameter Ara signatures and complete original pragma-preserving source. Source/parameter/port mismatches must remain unresolved and publish no RTL. Positive component boundary is a port-preserving wrapper around original Ara; no full target/SDK/RTL-consumer/runtime/platform equivalence claim.',
              full_matrix_complete=False)


def save():
    assert all(D(p) == h for p, h in pins.items())
    (out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')


def fixture(contract):
    ports = contract['ports']
    typ = lambda p: 'Clock' if p['type'] == 'Clock' else 'UInt<' + str(p['width']) + '>'
    decl = lambda p: '    ' + p['direction'] + ' ' + p['name'] + ' : ' + typ(p)
    lines = ['FIRRTL version 1.2.0', 'circuit Top :', '  extmodule AraBlackbox :']
    lines += [decl(p) for p in ports] + ['    defname = AraBlackbox']
    lines += ['    parameter ' + p['name'] + ' = ' + p['value'] for p in contract['parameters']]
    lines += ['  module Core :'] + [decl(p) for p in ports]
    lines += ['    output aliasClock : Clock', '    inst cpu of AraBlackbox', '    aliasClock <= clk_i']
    for p in ports:
        n = p['name']
        lines += ['    ' + ('cpu.' + n + ' <= ' + n if p['direction'] == 'input' else n + ' <= cpu.' + n)]
    lines += ['  module Top :', '    input hostClock : Clock', '    input hostReset : UInt<1>']
    lines += [decl(p) for p in ports]
    lines += ['    output aliasClock : Clock', '    inst core of Core', '    aliasClock <= core.aliasClock']
    for p in ports:
        n = p['name']
        lines += ['    ' + ('core.' + n + ' <= ' + n if p['direction'] == 'input' else n + ' <= core.' + n)]
    prefix = 'midas.passes.fame.'
    annos = [dict({'class': prefix + 'FAMEHostClock'}, target='~Top|Top>hostClock'),
             dict({'class': prefix + 'FAMEHostReset'}, target='~Top|Top>hostReset'),
             dict({'class': prefix + 'FAMETransformAnnotation'}, target='~Top|Core'),
             {'class': 'firrtl.transforms.BlackBoxPathAnno', 'target': 'Top.AraBlackbox', 'path': str(source)},
             dict({'class': prefix + 'FAMEChannelPortsAnnotation'}, localName='tick', ports=['~Top|Core>clk_i']),
             dict({'class': prefix + 'FAMEChannelConnectionAnnotation'}, globalName='tick',
                  channelInfo={'class': prefix + 'TargetClockChannel',
                               'clockInfo': [{'name': 'cpu', 'multiplier': 1, 'divisor': 1}], 'perClockMFMR': [1]},
                  sinks=['~Top|Top>clk_i'])]
    for p in ports:
        n = p['name']
        if n == 'clk_i':
            continue
        annos.append(dict({'class': prefix + 'FAMEChannelPortsAnnotation'}, localName=n,
                          clockPort='~Top|Core>aliasClock', ports=['~Top|Core>' + n]))
        annos.append(dict({'class': prefix + 'FAMEChannelConnectionAnnotation'}, globalName=n,
                          channelInfo={'class': prefix + 'PipeChannel', 'latency': 0}, clock='~Top|Top>aliasClock',
                          **{('sinks' if p['direction'] == 'input' else 'sources'): ['~Top|Top>' + n]}))
    return '\n'.join(lines) + '\n', annos


for contract in contracts:
    assert contract['source_sha256'] == D(source)
    lanes = next(p['value'] for p in contract['parameters'] if p['name'] == 'NLANES')
    for kind in ['original', 'changed-source', 'unlisted-parameter', 'changed-port']:
        directory = out / (lanes + '-lane-' + kind)
        directory.mkdir(exist_ok=False)
        selected = json.loads(json.dumps(contract))
        if kind == 'unlisted-parameter':
            next(p for p in selected['parameters'] if p['name'] == 'NLANES')['value'] = '3'
        if kind == 'changed-port':
            next(p for p in selected['ports'] if p['name'] == 'axi_req_o_w_bits_data')['width'] += 1
        text, annotations = fixture(selected)
        if kind == 'changed-source':
            changed = directory / 'AraBlackbox.sv'
            changed.write_bytes(source.read_bytes() + b'// stale source identity\n')
            next(a for a in annotations if a['class'] == 'firrtl.transforms.BlackBoxPathAnno')['path'] = str(changed)
        fir, anno = directory / 'probe.fir', directory / 'probe.anno.json'
        fir.write_text(text)
        anno.write_text(json.dumps(annotations, indent=2) + '\n')
        command = [str(tool), str(fir), str(anno), str(directory / 'native')]
        run = subprocess.run(command, cwd=root, capture_output=True, text=True)
        log = directory / 'emit.log'
        log.write_text(run.stdout + run.stderr)
        if kind == 'original':
            assert run.returncode == 0 and (directory / 'native.sv').is_file(), run.stderr
        else:
            assert run.returncode != 0 and 'unresolved combinational dependencies' in run.stderr and 'AraBlackbox' in run.stderr, run.stderr
            assert not (directory / 'native.sv').exists()
        checks = [fir, anno, log] + ([directory / 'native.sv', directory / 'native.mlir'] if kind == 'original' else [])
        pins.update({str(p): D(p) for p in checks})
        record['cases'].append(dict(lanes=lanes, kind=kind, command=command, returncode=run.returncode,
                                    RTL_emitted=(directory / 'native.sv').exists()))
        save()
        print(lanes, kind, 'passed', flush=True)
assert len(record['cases']) == 8
record['status'] = 'passed_both_original_Ara_native_FAME_boundaries_and_six_source_parameter_port_rejections'
save()
print(record['status'], flush=True)

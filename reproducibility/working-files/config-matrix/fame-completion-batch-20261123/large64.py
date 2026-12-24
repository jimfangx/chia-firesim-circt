from pathlib import Path
import collections
import hashlib
import json
import shlex
import subprocess
import sys
import time

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent / 'large64'
sys.path.insert(0, str(root / 'sims/firesim/sim/goldengate-circt/tools'))
import publication_resources
import verify_resource_headers
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


out.mkdir(exist_ok=False)
compiler = load(out.parent / 'compiler.json')
assert digest(compiler['path']) == compiler['sha256']
wholepath = out.parent / 'whole-verification.json'
whole = load(wholepath)
assert whole['status'] == 'passed_four_complete_native_comparisons_resources_SDK_and_full_RTL_consumers'
assert len(whole['cases']) == 4 and all(c['status'] == 'passed' for c in whole['cases'])
assert all(digest(p) == h for p, h in whole['input_sha256'].items())
originaldir = base / 'cloned-v4-source-20261122'
fidelitypath = originaldir / 'target-fidelity.json'
fidelity = load(fidelitypath)
assert fidelity['status'] == 'passed' and fidelity['identical_reachable_definitions'] == 2351
parentpath = originaldir / 'elaboration-results.json'
parent = load(parentpath)
assert parent['all_invocations_finished']
source = originaldir / 'firesim'
elaboration = next(e for e in parent['elaborations'] if e['name'] == 'firesim')
assert all(digest(source / n) == h for n, h in elaboration['products'].items())
annotations = load(source / 'FireSim.anno.json')
traces = [a for a in annotations if 'TracerV' in a.get('widgetClass', '')]
assert len(traces) == 64 and all(a['widgetConstructorKey']['retireWidth'] == 4 for a in traces)
referencepath = base / 'cloned-v4-index-native-20261122/native-results.json'
reference = load(referencepath)
f2reference = next(c for c in reference['cases'] if c['name'] == 'f2')
assert f2reference['status'] == 'compiled' and f2reference['returncode'] == f2reference['sdk_returncode'] == 0
pins = {str(p): digest(p) for p in [Path(__file__), wholepath, fidelitypath, parentpath, referencepath,
                                  Path(compiler['path']), source / 'FireSim.fir', source / 'FireSim.anno.json']}
record = dict(status='running', input_sha256=pins, compiler=compiler, cases=[],
    original_definitions=2351, original_cores=64, original_trace_bridges=64, original_retire_width=4,
    scope='Original complete64core MegaBOOMV4, same source/fidelity2351definitions and64retireWidth4trace bridges. New frozen completion-batching compiler after four complete e99 product-identity/SDK/resources/RTL comparisons. Actual F2 and source-supported Vitis control13; require all real products, SDK, resources and full synthesisFPGATop consumers. Compare F2 products against original previously completed a9a9 epoch, retaining compiler qualification. Old live jobs stay separate. No core/memory/trace reduction, timeout exclusion, defaultVitis12 support, FPGA or wholematrix pass.',
    full_matrix_complete=False)
proofpath = out / 'verification.json'


def save():
    assert all(digest(p) == h for p, h in pins.items())
    proofpath.write_text(json.dumps(record, indent=2) + '\n')


save()
constructors = lambda a: collections.Counter(json.dumps((r['widgetClass'], r.get('widgetConstructorKey')), sort_keys=True) for r in a if 'widgetClass' in r)
for name, platform, profile, options in [('f2', 'f2', 'BaseF2Config', []),
                                        ('vitis-control13', 'vitis', 'BaseVitisConfig', ['--control-address-bits=13'])]:
    directory = out / name
    directory.mkdir()
    candidate = directory / 'candidate'
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(candidate), '--compile-baseline', '--platform-config', profile,
               '--nic-mode=normal', '--output-filename-base', 'FireSim-generated'] + options
    case = dict(name=name, platform=platform, status='native_running', command=command)
    record['cases'].append(case)
    save()
    start = time.monotonic()
    with (directory / 'native.log').open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    case.update(native_returncode=run.returncode, native_seconds=round(time.monotonic() - start, 3))
    save()
    assert run.returncode == 0
    products, error = matrix.complete_files(candidate, platform)
    assert not error
    assert not (constructors(annotations) - constructors(load(candidate / 'post-bridge-extraction-all.json')))
    resource = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
    assert resource['status'] == 'passed', resource['errors']
    resourcepath = directory / 'resource-verification.json'
    resourcepath.write_text(json.dumps(resource, indent=2) + '\n')
    case.update(status='native_resources_passed_pending_SDK_RTL', products=products)
    if name == 'f2':
        referencecandidate = base / 'cloned-v4-index-native-20261122/native-f2'
        assert set(products) == set(f2reference['products'])
        changed = []
        for n, h in f2reference['products'].items():
            assert digest(referencecandidate / n) == h
            if n != 'firrtl_black_box_resource_files.f' and products[n] != h:
                changed.append(n)
        case.update(original_a9a9_native_seconds=f2reference['seconds'],
                    F2_unexpected_published_product_changes=changed)
        save()
        assert not changed, changed
        n = 'firrtl_black_box_resource_files.f'
        if n in products:
            assert (candidate / n).read_bytes() == (referencecandidate / n).read_bytes().replace(str(referencecandidate).encode(), str(candidate).encode())
    save()
    sdk = directory / 'sdk.cpp'
    sdk.write_bytes((base / 'lbp32/header-probe.cc').read_bytes())
    dep = directory / 'sdk.d'
    command = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep), '-MT', 'probe',
               '-I' + str(candidate), '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
               '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'), '-I' + str(root / '.conda-env/include'), str(sdk)]
    with (directory / 'sdk.log').open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    assert run.returncode == 0
    deps = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
    pins.update({str(Path(p).resolve()): digest(p) for p in deps})
    payload = directory / 'payload'
    staged = publication_resources.stage(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate, payload)
    command = [str(root / '.conda-env/bin/verilator'), '--lint-only', '--timing', '--top-module', 'FPGATop',
               '-Wno-fatal', '-DSYNTHESIS', '-I' + str(payload), '-I' + str(candidate), str(payload / 'FireSim-generated.sv'),
               str(root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v')]
    case.update(status='native_SDK_resources_passed_RTL_running', SDK_returncode=0, RTL_command=command)
    save()
    with (directory / 'full-RTL.log').open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    case.update(RTL_returncode=run.returncode, status='passed' if run.returncode == 0 else 'failed_full_RTL_consumer')
    pins.update({str(candidate / n): h for n, h in products.items()})
    pins.update({str(payload / n): h for n, h in staged['outputs'].items()})
    for p in [resourcepath, directory / 'native.log', directory / 'full-RTL.log', directory / 'sdk.log']:
        pins[str(p)] = digest(p)
    save()
    assert run.returncode == 0
    print(name, 'original64core full native/SDK/resources/RTL passed', case['native_seconds'], 'seconds', flush=True)
record['status'] = 'passed_original64core_MegaBOOMV4_F2_and_Vitis13_full_native_SDK_resources_RTL_consumers'
save()

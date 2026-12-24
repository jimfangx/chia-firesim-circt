from pathlib import Path
import hashlib
import json
import shlex
import subprocess
import sys
import time

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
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


compiler = load(out / 'compiler.json')
assert digest(compiler['path']) == compiler['sha256']
focusedpath = out / 'focused-v1.json'
focused = load(focusedpath)
assert focused['status'] == 'passed_shared_Cospike_validation_CPU_driver_regressions'
parentpath = base / 'tacit-observer-first24-20261123/all24-verification.json'
parent = load(parentpath)
assert parent['verified_cells'] == 24
assert all(digest(p) == h for p, h in parent['input_sha256'].items())
pins = {str(p): digest(p) for p in [Path(__file__), out / 'compiler.json', focusedpath, parentpath]}
record = dict(status='running', compiler=compiler, input_sha256=pins, cases=[],
              scope='New original empty-Cospike control endpoint integration regression: actual complete original TacitRocket F2 Printf/assert and TacitShuttle Vitis CSV/assert cells against frozen e99 byte-verified native products. Additional original ECC unit instrumentation fixture compares actual e99 normal, new normal and new debug modes. Require complete published RTL/headers/collateral identity, exact resource units/order with only directory relocation, actual SDK and full synthesisFPGATop consumers. Original hardware/events/clocks retained; no large64core performance or wholematrix pass inferred.',
              full_matrix_complete=False)
proofpath = out / 'whole-verification.json'
assert not proofpath.exists()


def save():
    assert all(digest(p) == h for p, h in pins.items())
    proofpath.write_text(json.dumps(record, indent=2) + '\n')


save()
plans = []
for name, target, platform, counter in [
        ('TacitRocket-F2-Printf-assert', 'chipyard.TacitRocketConfig', 'f2', 'WithAutoCounterPrintf'),
        ('TacitShuttle-Vitis-CSV-assert', 'chipyard.TacitShuttleConfig', 'vitis', 'WithAutoCounter')]:
    entries = [r for r in parent['rows'] if r['target'] == target and r['platform'] == platform
               and r['settings']['counter'] == counter and r['settings']['asserts'] == 'WithSynthAsserts']
    assert len(entries) == 1
    oldpath = base / 'tacit-observer-first24-20261123/rows' / entries[0]['row_id'] / 'result.json'
    old = load(oldpath)
    assert old['status'] == 'compiled' and old['returncode'] == 0
    assert digest(oldpath) == entries[0]['native_receipt_sha256']
    plans.append(dict(name=name, platform=platform, source=Path(old['input_dir']),
                      oldcandidate=oldpath.parent / 'candidate', oldproducts=old['products'],
                      command=old['command'], original_native_seconds=old['seconds'], reference=str(oldpath), debug=False))
    pins[str(oldpath)] = digest(oldpath)
    for n, h in old['inputs'].items():
        assert digest(Path(old['input_dir']) / n) == h
        pins[str(Path(old['input_dir']) / n)] = h
    for n, h in old['products'].items():
        assert digest(oldpath.parent / 'candidate' / n) == h
        pins[str(oldpath.parent / 'candidate' / n)] = h

oldcompiler = load(base / 'ara-original-resource-native-support-20261123/compiler.json')
assert digest(oldcompiler['path']) == oldcompiler['sha256']
ecc = base / 'unit-observer-v3-20261122/inputs'
ref = out / 'ECC-e99-reference'
refcommand = [oldcompiler['path'], str(ecc / 'FireSim.fir'), '--annotation-file', str(ecc / 'FireSim.anno.json'),
              '--output-dir', str(ref), '--compile-baseline', '--platform-config',
              'WithAutoCounter_WithSynthAsserts_WithPrintfSynthesis_BaseVitisConfig', '--output-filename-base', 'FireSim-generated']
with (out / 'ECC-e99-reference.log').open('w') as log:
    run = subprocess.run(refcommand, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
refproducts, error = matrix.complete_files(ref, 'vitis')
assert not error
for mode in ['normal', 'debug']:
    plans.append(dict(name='ECC-' + mode, platform='vitis', source=ecc, oldcandidate=ref,
                      oldproducts=refproducts, command=refcommand, original_native_seconds=None,
                      reference='actual_e99_fresh_ECC_reference', debug=mode == 'debug'))
pins[str(Path(oldcompiler['path']))] = oldcompiler['sha256']
for n in ['FireSim.fir', 'FireSim.anno.json']:
    pins[str(ecc / n)] = digest(ecc / n)
for n, h in refproducts.items():
    pins[str(ref / n)] = h

primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
for plan in plans:
    directory = out / plan['name']
    directory.mkdir(exist_ok=False)
    candidate = directory / 'candidate'
    command = list(plan['command'])
    command[0] = compiler['path']
    command[command.index('--output-dir') + 1] = str(candidate)
    if plan['debug']:
        command.append('--emit-debug-snapshots')
    case = dict(name=plan['name'], status='running', command=command, reference=plan['reference'])
    record['cases'].append(case)
    save()
    start = time.monotonic()
    with (directory / 'native.log').open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    case.update(native_returncode=run.returncode, native_seconds=round(time.monotonic() - start, 3))
    save()
    assert run.returncode == 0
    products, error = matrix.complete_files(candidate, plan['platform'])
    assert not error and set(products) == set(plan['oldproducts'])
    changed = [n for n in products if n != 'firrtl_black_box_resource_files.f' and products[n] != plan['oldproducts'][n]]
    case['unexpected_published_product_changes'] = changed
    save()
    assert not changed, changed
    if 'firrtl_black_box_resource_files.f' in products:
        name = 'firrtl_black_box_resource_files.f'
        oldtext = (plan['oldcandidate'] / name).read_bytes()
        assert (candidate / name).read_bytes() == oldtext.replace(str(plan['oldcandidate']).encode(), str(candidate).encode())
        for a, b in zip(oldtext.decode().splitlines(), (candidate / name).read_text().splitlines()):
            assert Path(a).name == Path(b).name and digest(a) == digest(b)
    resource = verify_resource_headers.audit(plan['source'] / 'FireSim.fir', plan['source'] / 'FireSim.anno.json', candidate)
    assert resource['status'] == 'passed', resource['errors']
    resourcepath = directory / 'resource-verification.json'
    resourcepath.write_text(json.dumps(resource, indent=2) + '\n')
    sdk = directory / 'sdk.cpp'
    sdk.write_bytes((base / 'lbp32/header-probe.cc').read_bytes())
    dep = directory / 'sdk.d'
    sdkcommand = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep), '-MT', 'probe',
                  '-I' + str(candidate), '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
                  '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'), '-I' + str(root / '.conda-env/include'), str(sdk)]
    with (directory / 'sdk.log').open('w') as log:
        checked = subprocess.run(sdkcommand, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    assert checked.returncode == 0
    dependencies = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
    pins.update({str(Path(p).resolve()): digest(p) for p in dependencies})
    payload = directory / 'payload'
    staged = publication_resources.stage(plan['source'] / 'FireSim.fir', plan['source'] / 'FireSim.anno.json', candidate, payload)
    lint = [str(root / '.conda-env/bin/verilator'), '--lint-only', '--timing', '--top-module', 'FPGATop',
            '-Wno-fatal', '-DSYNTHESIS', '-I' + str(payload), '-I' + str(candidate), str(payload / 'FireSim-generated.sv'), str(primitive)]
    with (directory / 'full-RTL.log').open('w') as log:
        checked = subprocess.run(lint, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    case.update(RTL_consumer_returncode=checked.returncode, SDK_returncode=0, resource_status=resource['status'],
                published_products=products, complete_RTL_command=lint, SDK_command=sdkcommand,
                all_non_filelist_published_products_byte_identical=True, resource_list_only_directory_relocated=True)
    save()
    assert checked.returncode == 0
    pins.update({str(candidate / n): h for n, h in products.items()})
    pins.update({str(payload / n): h for n, h in staged['outputs'].items()})
    for p in [resourcepath, directory / 'full-RTL.log', directory / 'sdk.log', directory / 'native.log']:
        pins[str(p)] = digest(p)
    case['status'] = 'passed'
    save()
    print(plan['name'], 'published byte identity, original resources, SDK and full RTL passed', flush=True)
record['status'] = 'passed_four_complete_native_comparisons_resources_SDK_and_full_RTL_consumers'
save()
print(record['status'], flush=True)

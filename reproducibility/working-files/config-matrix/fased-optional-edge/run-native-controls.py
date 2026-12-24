from pathlib import Path
import collections, hashlib, json, shlex, shutil, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
build = json.loads((out / 'build-result.json').read_text())
assert build['returncode'] == 0 and build['inputs_unchanged'] and build['protected_preserved']
binary = root / '.local/goldengate-circt-tests/goldengate-circt'
compiler = {'path': str(out / ('goldengate-circt-' + digest(binary))), 'sha256': digest(binary)}
assert not Path(compiler['path']).exists()
shutil.copy2(binary, compiler['path'])
matrix.write_json(out / 'compiler.json', compiler)
inputs = json.loads((out / 'inputs.json').read_text())
inventory = json.loads((root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json').read_text())
platforms = inventory['platforms']
plans = [(name, 'f2') for name in inputs['cases']]
plans += [(name, 'vitis') for name in ['none-named', 'explicit16-named', 'none-auto', 'explicit16-auto']]
plans += [('none-named', p) for p in platforms if p not in ['f2', 'vitis']]
assert len(plans) == 24
record = {'compiler': compiler, 'cases': [], 'planned_cases': len(plans),
          'all_invocations_finished': False, 'full_matrix_complete': False,
          'scope': 'Synthetic source-valid bridge controls across all platforms; optional/explicit constructor equivalence and actual SDK. Full4GiB aperture retained: Nitefury must reject physical capacity. Not named target coverage.'}
constructors = lambda xs: collections.Counter(json.dumps((a['widgetClass'], a.get('widgetConstructorKey')), sort_keys=True) for a in xs if 'widgetClass' in a)
matrix.write_json(out / 'native-controls.json', record)
for name, platform in plans:
    source = Path(inputs['cases'][name]['directory'])
    assert all(digest(source / n) == h for n, h in inputs['cases'][name]['input_sha256'].items())
    directory = out / ('native-' + name + '-' + platform)
    assert not directory.exists()
    profile = ('LBP32R32W_' if inputs['cases'][name]['capacity'] == 32 else '') + platforms[platform]
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(directory), '--compile-baseline', '--platform-config', profile,
               '--output-filename-base', 'FireSim-generated']
    log = out / ('native-' + name + '-' + platform + '.log')
    with log.open('w') as stream:
        run = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
    products, error = matrix.complete_files(directory, platform) if run.returncode == 0 else ({}, 'native compile failed')
    case = {'name': name, 'platform': platform, 'command': command, 'profile': profile,
            'returncode': run.returncode, 'products': products, 'output_error': error}
    if platform == 'nitefury':
        assert run.returncode == 1 and 'allocation exceeds physical host memory capacity' in log.read_text()
        case.update(status='expected_source_capacity_rejection', requested_bytes=1 << 32,
                    physical_capacity_bytes=1 << 30, target_aperture_shrunk=False)
    elif run.returncode == 0 and not error:
        assert not (constructors(json.loads((source / 'FireSim.anno.json').read_text())) -
                    constructors(json.loads((directory / 'post-bridge-extraction-all.json').read_text())))
        case['original_optional_constructor_retained'] = True
        origins = json.loads((directory / 'FireSim-generated.memory-origins.json').read_text())
        binding = origins['binding']
        assert hashlib.sha256((directory / 'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest() == binding['sha256']
        case['memory_origins_bound_to_rtl'] = True
        cpp = out / ('sdk-' + name + '-' + platform + '.cpp')
        cpp.write_bytes((root / '.local/config-matrix/lbp32/header-probe.cc').read_bytes())
        dep = cpp.with_suffix('.d')
        sdk = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep), '-MT', 'runtime-check',
               '-I' + str(directory), '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
               '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'), '-I' + str(root / '.conda-env/include'), str(cpp)]
        check = subprocess.run(sdk, capture_output=True, text=True)
        cpp.with_suffix('.log').write_text(check.stdout + check.stderr)
        case.update(sdk_command=sdk, sdk_returncode=check.returncode,
                    status='compiled' if check.returncode == 0 else 'sdk_failed')
        if check.returncode == 0:
            deps = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
            case['sdk_input_sha256'] = {str(Path(p).resolve()): digest(p) for p in deps}
    else:
        case.update(status='compile_failed', log_tail=log.read_text()[-6000:])
    record['cases'].append(case)
    record['counts'] = dict(collections.Counter(c['status'] for c in record['cases']))
    matrix.write_json(out / 'native-controls.json', record)
    print('FASED optional-edge control', name, platform, case['status'], flush=True)
record['all_invocations_finished'] = True
comparisons = []
def normalize(data, case):
    command = case['command']
    source = str(Path(command[1]).parent).encode()
    destination = command[command.index('--output-dir') + 1].encode()
    return data.replace(source, b'<INPUT>').replace(destination, b'<OUTPUT>')
for platform in ['f2', 'vitis']:
    for left, right in inputs['equivalent_pairs']:
        pair = [next((c for c in record['cases'] if c['name'] == n and c['platform'] == platform), None) for n in [left, right]]
        if any(c is None for c in pair): continue
        assert all(c['status'] == 'compiled' for c in pair)
        for product in ['FireSim-generated.sv', 'FireSim-generated.const.h']:
            data = [(Path(c['command'][c['command'].index('--output-dir') + 1]) / product).read_bytes() for c in pair]
            match = 'identical' if data[0] == data[1] else 'input_output_paths_only' if normalize(data[0], pair[0]) == normalize(data[1], pair[1]) else 'changed'
            comparisons.append({'platform': platform, 'left': left, 'right': right, 'product': product, 'comparison': match})
            assert match != 'changed', comparisons[-1]
record['optional_explicit_equivalence'] = comparisons
before = json.loads((out / 'before-results.json').read_text())
old = next(c for c in before['cases'] if c['name'] == 'explicit16-named')
assert old['returncode'] == 0
new = next(c for c in record['cases'] if c['name'] == 'explicit16-named' and c['platform'] == 'f2')
paths = [Path(c['command'][c['command'].index('--output-dir') + 1]) / 'FireSim-generated.sv' for c in [old, new]]
record['preexisting_explicit_control_rtl_unchanged'] = paths[0].read_bytes() == paths[1].read_bytes()
assert record['preexisting_explicit_control_rtl_unchanged']
matrix.write_json(out / 'native-controls.json', record)
print('FASED optional/explicit source-equivalent RTL/header checks passed', len(comparisons), flush=True)

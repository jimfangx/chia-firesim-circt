from pathlib import Path
from datetime import datetime, timezone
import collections, hashlib, json, re, shlex, subprocess, sys, time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
fidelity_path = out.parent / 'cloned-tile-frontend-v2-20261120/target-module-comparison.json'
fidelity = json.loads(fidelity_path.read_text())
assert fidelity['status'] == 'passed'
assert all(digest(p) == h for p, h in fidelity['input_sha256'].items())
rocket_fidelity=json.loads((out.parent/'cloned-rocket-frontend-20261120/target-module-comparison.json').read_text())
assert rocket_fidelity['status']=='passed'and all(digest(p)==h for p,h in rocket_fidelity['input_sha256'].items())
compiler = json.loads((root / '.local/config-matrix/control-address-width-20261122/compiler.json').read_text())
assert digest(compiler['path']) == compiler['sha256']
manifest = json.loads((root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json').read_text())
constructors = lambda xs: collections.Counter(json.dumps((x['widgetClass'], x.get('widgetConstructorKey')), sort_keys=True)
    for x in xs if 'widgetClass' in x)
plans=[]
for folder,target in [('cloned-tile-frontend-v2-20261120','chipyard.Cloned64MegaBoomV3Config'),('cloned-rocket-frontend-20261120','chipyard.Cloned64RocketConfig')]:
 plans.append({'name':target.rsplit('.',1)[-1]+'-control13-vitis','target':target,
 'source':str(out.parent/folder/'clone-repaired'),'platform':'vitis',
 'profile':manifest['platforms']['vitis']})
record = {'compiler': compiler, 'planned_cells': len(plans), 'cases': [],
          'fidelity_receipt_sha256': digest(fidelity_path), 'all_invocations_finished': False,
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False,
          'scope': 'Exact original64-clone BOOM and Rocket targets on Vitis with explicit original CtrlNastiKey address-width override13. All64trace bridges and source architecture retained. Frozen40ba compiler has passed Vitis13whole-design+SDK and original/native physical pin checks. Source/core hierarchy and deterministic64-hart trace ordering verified before native compile.'}
def save():
    matrix.write_json(out / 'native-results.json', record)
save()
for plan in plans:
    source, directory = out / plan['source'], out / ('native-' + plan['name'])
    assert not directory.exists()
    inputs = {str(source / n): digest(source / n) for n in ['FireSim.fir', 'FireSim.anno.json']}
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file',
               str(source / 'FireSim.anno.json'), '--output-dir', str(directory),
               '--compile-baseline', '--platform-config', plan['profile'],
               '--nic-mode=normal', '--output-filename-base', 'FireSim-generated']
    command.append('--control-address-bits=13')
    print('Prototype-aware native compile starting', plan['name'], flush=True)
    start = time.monotonic()
    with (out / (plan['name'] + '.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    products, error = matrix.complete_files(directory, plan['platform']) if run.returncode == 0 else ({}, 'native compile failed')
    step = {**plan, 'command': command, 'returncode': run.returncode,
            'seconds': round(time.monotonic() - start, 3), 'input_sha256': inputs,
            'products': products, 'error': error,
            'status': 'compiled' if run.returncode == 0 and not error else 'compile_failed'}
    matrix.write_json(out / ('execution-' + plan['name'] + '.json'), step)
    assert all(digest(p) == h for p, h in inputs.items())
    if step['status'] == 'compiled':
        before = json.loads((source / 'FireSim.anno.json').read_text())
        after = json.loads((directory / 'post-bridge-extraction-all.json').read_text())
        assert not (constructors(before) - constructors(after))
        step['original_bridge_constructors_retained'] = True
        rtl = (directory / 'FireSim-generated.sv').read_bytes()
        origins = json.loads((directory / 'FireSim-generated.memory-origins.json').read_text())
        binding = origins['binding']
        assert hashlib.sha256(rtl[:binding['bytes']]).hexdigest() == binding['sha256']
        step['memory_origins_bound_to_rtl'] = True
        header=(directory/'FireSim-generated.const.h').read_text()
        assert '.ctrl = AXI4Config{1, 13, 32}'in header
        assert header.count('new tracerv_t(')==64
        step['all64trace_drivers_retained']=True
        step['control_address_bits']=13
        graph = directory / 'fame-model-graph.json'
        if graph.exists():
            step['model_graph'] = json.loads(graph.read_text())
        if 'WithMultiCycleRamModels' in plan['profile']:
            log = (out / (plan['name'] + '.log')).read_text()
            selected = re.findall(r'Materialized (\d+) selected native SRAM definitions', log)
            assert selected and int(selected[-1]) > 0, 'RAM request must activate real selected memories'
            step['selected_native_sram_definitions'] = int(selected[-1])
            assert step['model_graph']['threading_requested']
            if '.Cloned64' in plan['target']:
                assert step['model_graph']['threaded_groups'] > 0
                assert step['model_graph']['shared_threads'] >= 64
        cpp = out / ('sdk-' + plan['name'] + '.cpp')
        cpp.write_bytes((root / '.local/config-matrix/lbp32/header-probe.cc').read_bytes())
        dep = cpp.with_suffix('.d')
        sdk = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep),
               '-MT', 'runtime-check', '-I' + str(directory),
               '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
               '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'),
               '-I' + str(root / '.conda-env/include'), str(cpp)]
        check = subprocess.run(sdk, capture_output=True, text=True)
        cpp.with_suffix('.log').write_text(check.stdout + check.stderr)
        step.update(sdk_command=sdk, sdk_returncode=check.returncode)
        if check.returncode:
            step['status'] = 'sdk_failed'
        else:
            deps = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
            step['sdk_input_sha256'] = {str(Path(p).resolve()): digest(p) for p in deps}
    else:
        step['log_tail'] = (out / (plan['name'] + '.log')).read_text()[-7000:]
    record['cases'].append(step)
    save()
    print('Prototype-aware native compile terminal', plan['name'], step['status'], flush=True)
    if step['status'] != 'compiled':
        raise SystemExit(1)
record['all_invocations_finished'] = True
save()

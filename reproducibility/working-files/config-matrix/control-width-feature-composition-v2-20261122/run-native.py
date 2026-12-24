from pathlib import Path
from datetime import datetime, timezone
import collections, hashlib, json, re, shlex, subprocess, sys, time
from types import SimpleNamespace

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
compiler=json.load(open(out/'compiler.json'));assert digest(compiler['path'])==compiler['sha256']
manifest=json.load(open(root/'.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json'))
previous=json.load(open(root/'.local/config-matrix/latency-pipe-llc-integration-v2/regression-results.json'))
rocket=next(c for c in previous['cases']if c['target']=='chipyard.RocketConfig'and c['platform']=='vitis')
feature=next(c for c in previous['cases']if 'FeatureChecks'in c['target'])
rocc=root/'.local/config-matrix/library-rocket-feature-probes-20261120/inputs/d6cab891897185a79b48b24c89d8917d109200256ba9fc46a5387fa50992e5c9'
constructors = lambda xs: collections.Counter(json.dumps((x['widgetClass'], x.get('widgetConstructorKey')), sort_keys=True)
    for x in xs if 'widgetClass' in x)
plans=[]
def add(name,target,source,platform,bits=None,options='',reference=None):
 plans.append({'name':name,'target':target,'source':str(source),'platform':platform,
 'profile':(options+'_'if options else '')+manifest['platforms'][platform],'bits':bits,'reference':reference})
for platform in ['f2','corigin']:
 for bits,mode in [(13,'WithAutoCounter'),(16,'WithAutoCounterPrintf')]:
  add('feature-'+platform+'-'+str(bits),feature['target'],Path(feature['command'][1]).parent,platform,bits,mode+'_WithSynthAsserts_WithPrintfSynthesis')
assert len(plans)==4
record = {'compiler': compiler, 'planned_cells': len(plans), 'cases': [],
          'all_invocations_finished': False,
          'started_utc': datetime.now(timezone.utc).isoformat(), 'full_matrix_complete': False,
          'scope': 'Original feature-instrumented BOOM trace generator on F2/corigin at13/16control bits with actual assertions, CSV/printf counters and synthesized print options. Complements Vitis ID1 cases with CPU platform ID12 cases; full requested matrix incomplete.'}
def save():
    matrix.write_json(out / 'native-results.json', record)
save()
for plan in plans:
    source, directory = out / plan['source'], out / ('native-' + plan['name'])
    assert not directory.exists()
    reused = root / '.local/config-matrix/control-width-feature-composition-20261122' / ('execution-' + plan['name'] + '.json')
    prior = json.load(open(reused)) if reused.exists() else None
    if prior:
        assert prior['returncode'] == 0 and prior['status'] == 'compiled'
        directory = Path(prior['command'][prior['command'].index('--output-dir') + 1])
        assert all(digest(directory / n) == h for n, h in prior['products'].items())
    inputs = {str(source / n): digest(source / n) for n in ['FireSim.fir', 'FireSim.anno.json']}
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file',
               str(source / 'FireSim.anno.json'), '--output-dir', str(directory),
               '--compile-baseline', '--platform-config', plan['profile'],
               '--nic-mode=normal', '--output-filename-base', 'FireSim-generated']
    if plan['bits'] is not None:command.append('--control-address-bits='+str(plan['bits']))
    print('Prototype-aware native compile starting', plan['name'], flush=True)
    start = time.monotonic()
    if prior:
        assert prior['command'] == command and prior['input_sha256'] == inputs
        run = SimpleNamespace(returncode=0)
    else:
        with (out / (plan['name'] + '.log')).open('w') as log:
            run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    products, error = matrix.complete_files(directory, plan['platform']) if run.returncode == 0 else ({}, 'native compile failed')
    step = {**plan, 'command': command, 'returncode': run.returncode,
            'seconds': round(time.monotonic() - start, 3), 'input_sha256': inputs,
            'products': products, 'error': error,
            'status': 'compiled' if run.returncode == 0 and not error else 'compile_failed'}
    if prior:
        step.update(reused_native_receipt=str(reused), reused_native_receipt_sha256=digest(reused), native_invocation_reused=True)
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
        actual=re.search(r'\.ctrl = AXI4Config\{(\d+), (\d+), (\d+)\}',header)
        assert actual
        expected=plan['bits']if plan['bits']is not None else (12 if plan['platform']=='vitis'else 25)
        assert int(actual[2])==expected and int(actual[3])==32
        step['actual_header_control_address_bits']=int(actual[2])
        assert int(actual[1])==12
        text=rtl.decode()
        assert re.search(r'^module GGAssertionBridgeHost\(',text,re.M)
        assert 'new synthesized_assertions_t(' in header
        if 'WithAutoCounterPrintf' not in plan['profile']:
            assert re.search(r'^module GGAutoCounterBridgeHost\(',text,re.M)
            assert 'new autocounter_t(' in header
        else:
            assert 'synthesized_prints_t' in header and '[AutoCounter]' in header
            assert re.search(r'^module GGPrintBridgeHost\(',text,re.M)
        step['nonempty_assertion_and_counter_hardware']=True
        if plan['platform']=='vitis':
            sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/test/Transforms'))
            import HostMemoryCrossbarRTLTest as rtl_ports
            ports=rtl_ports.ports(rtl_ports.module(rtl.decode(),'VitisShim'))
            assert ports['s_axi_lite_awaddr']==ports['s_axi_lite_araddr']==('input',expected)
            step['physical_vitis_control_pins_match']=True
        if plan['reference']:
            old=plan['reference'];prior=Path(old['command'][old['command'].index('--output-dir')+1])
            classifications={}
            for name,h in old['products'].items():
                assert digest(prior/name)==h
                left,right=(prior/name).read_bytes(),(directory/name).read_bytes()
                if left==right:classifications[name]='identical'
                elif left.replace(str(prior).encode(),b'@OUTPUT@')==right.replace(str(directory).encode(),b'@OUTPUT@'):classifications[name]='output_path_only'
                else:raise AssertionError('Default product changed: '+name)
            step['default_products']=classifications

        graph = directory / 'fame-model-graph.json'
        if graph.exists():
            step['model_graph'] = json.loads(graph.read_text())
        if 'WithMultiCycleRamModels' in plan['profile']:
            log = (out / (plan['name'] + '.log')).read_text()
            selected = re.findall(r'Materialized (\d+) selected native SRAM definitions', log)
            assert selected and int(selected[-1]) > 0, 'RAM request must activate real selected memories'
            step['selected_native_sram_definitions'] = int(selected[-1])
            assert step['model_graph']['threading_requested']
            if plan['source'] == 'clone-repaired':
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

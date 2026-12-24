from pathlib import Path
import collections, json, shlex, subprocess, sys, time
from types import SimpleNamespace
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
compiler = json.loads((out / 'compiler.json').read_text())
assert digest(compiler['path']) == compiler['sha256']
source_receipt = root / '.local/config-matrix/library-rocket-feature-probes-20261120/inputs/d6cab891897185a79b48b24c89d8917d109200256ba9fc46a5387fa50992e5c9/result.json'
source = source_receipt.parent
frontend = json.loads(source_receipt.read_text())
assert frontend['status'] == 'elaborated'
assert all(digest(source / p) == h for p, h in frontend['products'].items())
plans = [
    ('f2-asserts', 'f2', 'LBP32R32W_WithSynthAsserts_BaseF2Config'),
    ('vitis-asserts', 'vitis', 'LBP32R32W_WithSynthAsserts_BaseVitisConfig'),
    ('f2-banked-csv-asserts', 'f2', 'FRFCFS16GBQuadRankBankedLLC4MB_WithAutoCounter_WithSynthAsserts_BaseF2Config'),
    ('vitis-banked-csv-asserts', 'vitis', 'FRFCFS16GBQuadRankBankedLLC4MB_WithAutoCounter_WithSynthAsserts_BaseVitisConfig'),
    ('f2-fcfs-printf-asserts', 'f2', 'FCFS16GBQuadRankLLC4MB_WithAutoCounterPrintf_WithSynthAsserts_BaseF2Config'),
    ('f2-baseline-control', 'f2', 'BaseF2Config')]
record = {'compiler': compiler, 'source_receipt': str(source_receipt),
          'source_receipt_sha256': digest(source_receipt),
          'frontend_sha256': '8daf9829b22735b33c3c9e9e510d76220b7b83b50d09ba0e18f0243cf0979236',
          'input_sha256': {str(source / p): h for p, h in frontend['products'].items()},
          'cases': [], 'planned_cases': len(plans), 'all_invocations_finished': False,
          'full_matrix_complete': False, 'started_utc': datetime.now(timezone.utc).isoformat()}
constructors = lambda xs: collections.Counter(json.dumps((x['widgetClass'], x.get('widgetConstructorKey')), sort_keys=True) for x in xs if 'widgetClass' in x)
matrix.write_json(out / 'integration-results.json', record)
for name, platform, profile in plans:
    directory = out / ('integration-' + name)
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(directory), '--compile-baseline', '--platform-config', profile,
               '--nic-mode=normal', '--output-filename-base', 'FireSim-generated']
    start = time.monotonic()
    resumed = directory.exists()
    if resumed:
        # Attempt zero completed this exact native invocation, then its source
        # comparison rejected the emitter's removal of one terminal newline.
        assert name == 'f2-asserts'
        existing, error = matrix.complete_files(directory, platform)
        assert existing and not error
        assert (out / (name + '.log')).read_text().endswith('FireSim-generated.sv\n')
        run = SimpleNamespace(returncode=0)
    else:
        with (out / (name + '.log')).open('w') as log:
            run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    products, error = matrix.complete_files(directory, platform) if run.returncode == 0 else ({}, 'native compile failed')
    case = {'name': name, 'platform': platform, 'profile': profile, 'command': command,
            'returncode': run.returncode, 'seconds': round(time.monotonic() - start, 3),
            'products': products, 'error': error,
            'status': 'compiled' if run.returncode == 0 and not error else 'compile_failed'}
    if resumed: case['resumed_completed_native_invocation_from_attempt0'] = True
    if case['status'] == 'compiled':
        assert not (constructors(json.loads((source / 'FireSim.anno.json').read_text())) - constructors(json.loads((directory / 'post-bridge-extraction-all.json').read_text())))
        case['original_bridge_constructors_retained'] = True
        inline = [x for x in json.loads((source / 'FireSim.anno.json').read_text()) if x.get('class') == 'firrtl.transforms.BlackBoxInlineAnno' and x.get('name') == 'RoccBlackBox.v']
        assert len(inline) == 1
        emitted_source = (directory / 'RoccBlackBox.v').read_text()
        assert emitted_source == inline[0]['text'] or (inline[0]['text'].endswith('\n') and emitted_source == inline[0]['text'][:-1])
        case['blackbox_source_preserved'] = True
        case['source_comparison'] = 'identical' if emitted_source == inline[0]['text'] else 'one_terminal_newline_removed_by_emitter'
        if 'WithSynthAsserts' in profile:
            assertions = [x['widgetConstructorKey'] for x in json.loads((directory / 'post-debug-synthesis-all.json').read_text()) if x.get('widgetClass') == 'midas.widgets.AssertBridgeModule']
            assert assertions and sum(len(a['assertMessages']) for a in assertions) == 4989
            case['synthesized_assertions_retained'] = 4989
        cpp = out / ('sdk-' + name + '.cpp')
        cpp.write_bytes((root / '.local/config-matrix/lbp32/header-probe.cc').read_bytes())
        dep = cpp.with_suffix('.d')
        sdk = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep), '-MT', 'runtime-check',
               '-I' + str(directory), '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
               '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'), '-I' + str(root / '.conda-env/include'), str(cpp)]
        check = subprocess.run(sdk, capture_output=True, text=True)
        cpp.with_suffix('.log').write_text(check.stdout + check.stderr)
        case.update(sdk_command=sdk, sdk_returncode=check.returncode)
        if check.returncode:
            case['status'] = 'sdk_failed'
        else:
            deps = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
            case['sdk_input_sha256'] = {str(Path(p).resolve()): digest(p) for p in deps}
        if name == 'f2-baseline-control':
            old = root / '.local/config-matrix/library-rocket-feature-probes-20261120/rows/78b00308231cdfea4b81060630be20dc907df3267fe52bb0d883e01f29008eaa/candidate'
            case['baseline_rtl_unchanged'] = (directory / 'FireSim-generated.sv').read_bytes() == (old / 'FireSim-generated.sv').read_bytes()
            assert case['baseline_rtl_unchanged']
    else:
        case['log_tail'] = (out / (name + '.log')).read_text()[-7000:]
    record['cases'].append(case)
    record['counts'] = dict(collections.Counter(c['status'] for c in record['cases']))
    matrix.write_json(out / 'integration-results.json', record)
    print('RoCC native integration', name, case['status'], flush=True)
    if case['status'] != 'compiled':
        print(case.get('log_tail', case.get('error')), flush=True)
record['all_invocations_finished'] = True
matrix.write_json(out / 'integration-results.json', record)

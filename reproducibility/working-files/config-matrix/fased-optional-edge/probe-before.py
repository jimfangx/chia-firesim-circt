from pathlib import Path
import hashlib, json, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
compiler = json.loads((root / '.local/config-matrix/rocc-blackbox-dependencies/compiler.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(compiler['path']) == compiler['sha256']
inputs = json.loads((out / 'inputs.json').read_text())
record = {'compiler': compiler, 'cases': [], 'all_invocations_finished': False,
          'scope': 'Pre-fix immutable48028 compiler: actual None-edge failure and its source-equivalent explicit256-beat constructor control.'}
for name in ['none-named', 'explicit16-named']:
    source = Path(inputs['cases'][name]['directory'])
    assert all(digest(source / n) == h for n, h in inputs['cases'][name]['input_sha256'].items())
    command = [compiler['path'], str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(out / ('before-' + name)), '--compile-baseline',
               '--platform-config', 'BaseF2Config', '--output-filename-base', 'FireSim-generated']
    with (out / ('before-' + name + '.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    case = {'name': name, 'command': command, 'returncode': run.returncode,
            'log_tail': (out / ('before-' + name + '.log')).read_text()[-3000:]}
    record['cases'].append(case)
    (out / 'before-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Pre-fix optional-edge control', name, run.returncode, flush=True)
record['all_invocations_finished'] = True
(out / 'before-results.json').write_text(json.dumps(record, indent=2) + '\n')

from pathlib import Path
import hashlib, json, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
from frontend_overlay import overlay

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
base = root / '.local/config-matrix/raw-uart-tsi-frontend-20261122/frontend.jar'
original = root / 'generators/chipyard/src/main/scala/example/CustomChipTop.scala'
change = json.loads((out / 'source-change.json').read_text())
assert sha(original) == change['original_sha256']
template = json.loads((root / '.local/config-matrix/library-rocket-adapter/v2/attempt0/compile-command.json').read_text())['command']
for variant in ['repaired', 'reference']:
    directory = out / variant
    directory.mkdir(exist_ok=False)
    source = out / (variant + '-source') / 'CustomChipTop.scala'
    assert sha(source) == change[variant + '_sha256']
    inputs = {str(p): sha(p) for p in [base, original, source, out / 'source-change.json', Path(__file__),
              root / '.classpath_cache/firechip.jar', root / '.local/goldengate-circt-tests/goldengate-print-binding-test']}
    command = template[:template.index('-d')]
    command[command.index('-classpath') + 1] = str(base)
    classes = directory / 'classes'
    classes.mkdir()
    command += ['-d', str(classes), str(source)]
    with (directory / 'compile.log').open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    result = {'command': command, 'input_sha256': inputs, 'returncode': run.returncode,
              'inputs_unchanged': all(sha(p) == h for p, h in inputs.items()),
              'scope': 'Only the original unused Scala IO-cell-map lookup is repaired or disabled for reference; original custom cells, ChipTop, and UART binder source bodies otherwise retained.'}
    (directory / 'build-result.json').write_text(json.dumps(result, indent=2) + '\n')
    assert run.returncode == 0, (directory / 'compile.log').read_text()
    assert result['inputs_unchanged']
    overlay(base, classes, directory / 'frontend.jar', directory / 'frontend-build.json')
    print('Custom ChipTop lookup frontend built', variant, flush=True)

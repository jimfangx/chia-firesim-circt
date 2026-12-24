from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
build = root / '.local/goldengate-circt-tests'
load = lambda p: json.loads(Path(p).read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler = load(out / 'compiler.json')
assert digest(compiler['path']) == digest(build / 'goldengate-circt') == compiler['sha256']
last = build / 'Testing/Temporary/LastTest.log'
before = out / 'LastTest.before-focused-v2.log'
assert not before.exists()
if last.exists():
    shutil.copyfile(last, before)
command = [str(root / '.conda-env/bin/ctest'), '--test-dir', str(build), '--output-on-failure',
           '--no-tests=error', '-j1', '-R',
           '^goldengate-(f2-compiler-config|single-model-donttouch|fame-fired-state|fame-model-controls|fame-output-selection|fame-channel-clock-domains|fame-virtual-clock-construction)$']
with (out / 'focused-v2-ctest.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert last.exists()
shutil.copyfile(last, out / 'LastTest.focused-v2.log')
text = (out / 'focused-v2-ctest.log').read_text()
count = re.search(r'100% tests passed, 0 tests failed out of (\d+)', text)
record = dict(status='passed_focused_FAME_completion_regressions' if run.returncode == 0 and count else 'failed_focused_FAME_completion_regressions',
              command=command, returncode=run.returncode, passed_tests=int(count[1]) if count else None,
              compiler_sha256=compiler['sha256'], input_sha256={str(p): digest(p) for p in [Path(__file__), out / 'compiler.json',
                  out / 'focused-v2-ctest.log', out / 'LastTest.focused-v2.log']},
              scope='Existing actual source-based finishing/fired/clock controls, model-output selection, original multi-clock domains and production single-model DontTouch boundary. No whole-target product identity, large-model performance or wholematrix pass inferred.', full_matrix_complete=False)
(out / 'focused-v2-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], record['passed_tests'], flush=True)
raise SystemExit(0 if record['status'].startswith('passed') else 1)

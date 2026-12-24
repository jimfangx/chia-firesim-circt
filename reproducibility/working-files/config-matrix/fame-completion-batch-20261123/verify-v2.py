from pathlib import Path
import hashlib
import json
import subprocess
import time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
build = root / '.local/goldengate-circt-tests'
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler = json.loads((out / 'compiler.json').read_text())
command = [str(root / '.conda-env/bin/cmake'), '--build', str(build), '--parallel', '2', '--target',
           'goldengate-fame-model-controls-test', 'goldengate-fame-virtual-clock-controls-test']
start = time.monotonic()
with (out / 'missing-tests-build.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record = dict(command=command, returncode=run.returncode, seconds=time.monotonic() - start,
              native_compiler_unchanged=digest(build / 'goldengate-circt') == compiler['sha256'],
              protected_print_binary_unchanged=digest(build / 'goldengate-print-binding-test') == '840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45')
(out / 'missing-tests-build-result.json').write_text(json.dumps(record, indent=2) + '\n')
assert run.returncode == 0 and record['native_compiler_unchanged'] and record['protected_print_binary_unchanged']
for script, logfile in [('focused-v2.py', 'focused-v2-launcher.log'), ('whole.py', 'whole-launcher.log')]:
    with (out / logfile).open('w') as log:
        run = subprocess.run(['python3', str(out / script)], cwd=root, stdout=log, stderr=subprocess.STDOUT)
    if run.returncode:
        raise SystemExit(run.returncode)

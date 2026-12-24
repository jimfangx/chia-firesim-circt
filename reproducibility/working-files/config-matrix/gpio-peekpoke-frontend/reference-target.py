from pathlib import Path
import fcntl
import json
import os
import re
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

directory = work / 'original-target'
frontend = ROOT / '.local/config-matrix/cloned-trace/frontend.jar'
assert matrix.digest(frontend) == '271365352bd7d5aaf4e9c36c38aeb42fd2aa35142f1f8d2ac1483d2c6c97df76'
command = [str(ROOT / '.conda-env/lib/jvm/bin/java'), '-Xmx6G', '-cp', str(frontend),
           'chipyard.Generator', '--target-dir', str(directory), '--name', 'OriginalGPIO',
           '--top-module', 'chipyard.harness.TestHarness', '--configs', 'chipyard.GPIORocketConfig']
env = dict(os.environ)
env['RISCV'] = str(ROOT / '.conda-env/riscv-tools')
env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
with (ROOT / '.local/config-matrix/frontend.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    result = matrix.execute(command, directory, 900, env)
matrix.write_json(work / 'original-target-run.json', result)
print('Original unadapted GPIORocket TestHarness', result['returncode'], flush=True)
assert result['returncode'] == 0, result.get('stderr_tail', '')[-2000:]
original = directory / 'OriginalGPIO.fir'
adapted = ROOT / '.local/config-matrix/gpio-peekpoke-before-native-20261120/inputs/f08debfe825e8414631177231983481a227b13658d24173d42ebbe0fc8a41807/FireSim.fir'
def body(path, name):
    text = path.read_text()
    match = re.search(r'^  module ' + name + r'\s*:.*?(?=^  (?:module|extmodule) |\Z)', text, re.M | re.S)
    assert match, name
    return match[0]
before, after = body(original, 'TLGPIO'), body(adapted, 'TLGPIO')
(work / 'original-TLGPIO.fir').write_text(before)
(work / 'adapted-TLGPIO.fir').write_text(after)
identical = before == after
matrix.write_json(work / 'peripheral-definition-comparison.json', {'module': 'TLGPIO',
    'byte_identical': identical, 'original_sha256': matrix.digest(work / 'original-TLGPIO.fir'),
    'adapted_sha256': matrix.digest(work / 'adapted-TLGPIO.fir'),
    'original_input_sha256': matrix.digest(original), 'adapted_input_sha256': matrix.digest(adapted),
    'scope': 'Complete actual peripheral module body, including registers and bus behavior; original TestHarness versus explicit FireSim digital GPIO adaptation.'})
print('Complete original/adapted TLGPIO definition byte-identical:', identical, flush=True)
if not identical:
    import difflib
    print('\n'.join(list(difflib.unified_diff(before.splitlines(), after.splitlines()))[:45]), flush=True)

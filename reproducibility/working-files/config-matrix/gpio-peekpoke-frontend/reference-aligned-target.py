from pathlib import Path
import fcntl
import json
import os
import re
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

directory = work / 'aligned-original-target'
frontend = ROOT / '.local/config-matrix/cloned-trace/frontend.jar'
command = [str(ROOT / '.conda-env/lib/jvm/bin/java'), '-Xmx6G', '-cp', str(frontend),
           'chipyard.Generator', '--target-dir', str(directory), '--name', 'AlignedGPIO',
           '--top-module', 'chipyard.harness.TestHarness', '--configs',
           'firechip.chip.WithMinimalFireSimDesignTweaks,chipyard.config.WithTraceIO,chipyard.GPIORocketConfig']
env = dict(os.environ)
env['RISCV'] = str(ROOT / '.conda-env/riscv-tools')
env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
with (ROOT / '.local/config-matrix/frontend.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    result = matrix.execute(command, directory, 900, env)
matrix.write_json(work / 'aligned-original-target-run.json', result)
print('Original analog GPIO with the same minimal FireSim tweaks', result['returncode'], flush=True)
assert result['returncode'] == 0, result.get('stderr_tail', '')[-2500:]
original = directory / 'AlignedGPIO.fir'
adapted = ROOT / '.local/config-matrix/gpio-peekpoke-before-native-20261120/inputs/f08debfe825e8414631177231983481a227b13658d24173d42ebbe0fc8a41807/FireSim.fir'
def body(path):
    text = path.read_text()
    match = re.search(r'^  module TLGPIO\s*:.*?(?=^  (?:module|extmodule) |\Z)', text, re.M | re.S)
    assert match
    return match[0]
before, after = body(original), body(adapted)
(work / 'aligned-original-TLGPIO.fir').write_text(before)
matrix.write_json(work / 'aligned-peripheral-definition-comparison.json', {'module': 'TLGPIO',
    'byte_identical': before == after, 'original_sha256': matrix.digest(work / 'aligned-original-TLGPIO.fir'),
    'adapted_sha256': matrix.digest(work / 'adapted-TLGPIO.fir'),
    'original_input_sha256': matrix.digest(original), 'adapted_input_sha256': matrix.digest(adapted),
    'scope': 'Complete peripheral with identical minimal FireSim tweaks in both cases; original analog IO wrapper versus new digital GPIO bridge.',
    'unadapted_baseline_was_different': 'Removing debug reduces TileLink source IDs from11 to10 bits; disabling monitors removes the TLMonitor. These precede the GPIO adapter and are retained separately.'})
print('Aligned original/adapted complete TLGPIO definition byte-identical:', before == after, flush=True)
if before != after:
    import difflib
    print('\n'.join(list(difflib.unified_diff(before.splitlines(), after.splitlines()))[:35]), flush=True)
assert before == after

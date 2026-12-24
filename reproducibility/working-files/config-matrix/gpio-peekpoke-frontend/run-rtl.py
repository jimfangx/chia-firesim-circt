from pathlib import Path
import json
import re
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

assert len(json.loads((work / 'test-runs.json').read_text())['runs']) == 4
firtool = ROOT / '.conda-env/riscv-tools/bin/firtool'
commands = []
for width in (1, 4, 40):
    command = [str(firtool), str(work / f'pin-model-{width}.fir'), '-o', str(work / f'pin-model-{width}.sv')]
    with (work / f'firtool-{width}.log').open('w') as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    commands.append({'command': command, 'returncode': result.returncode})
    assert result.returncode == 0, (work / f'firtool-{width}.log').read_text()[-3000:]
source = ROOT / 'generators/chipyard/src/main/scala/iocell/IOCell.scala'
text = source.read_text()
match = re.search(r'class GenericDigitalGPIOCell\b.*?lazy val impl = s"""(.*?)"""', text, re.S)
assert match and 'assign i = ie ? pad' in match[1]
reference = work / 'GenericDigitalGPIOCell.v'
reference.write_text(match[1])
tb = ROOT / 'generators/firechip/chip/src/test/scala/GPIOPinModel_tb.sv'
command = [str(ROOT / '.conda-env/bin/verilator'), '--binary', '--timing', '--top-module', 'tb',
           '--Mdir', str(work / 'rtl-obj'), '-Wno-fatal', '-j', '2',
           str(work / 'pin-model-4.sv'), str(reference), str(tb)]
with (work / 'rtl-build.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
commands.append({'command': command, 'returncode': result.returncode})
if result.returncode:
    print((work / 'rtl-build.log').read_text()[-4000:])
    raise SystemExit(result.returncode)
binary = work / 'rtl-obj/Vtb'
sha = matrix.digest(binary)
with (work / 'rtl-run.log').open('w') as log:
    result = subprocess.run([str(binary)], stdout=log, stderr=subprocess.STDOUT)
text = (work / 'rtl-run.log').read_text()
print(text, flush=True)
assert result.returncode == 0 and 'PASS GPIO vectors=12048 ' in text and matrix.digest(binary) == sha
match = re.search(r'source_comparisons=(\d+) contending_samples=(\d+)', text)
matrix.write_json(work / 'rtl-verification.json', {'passed': True, 'commands': commands,
    'vectors': 12048, 'source_comparisons': int(match[1]), 'contending_samples_not_claimed_equivalent': int(match[2]),
    'controls_per_pin_observed': 8, 'rtl_widths_emitted': [1, 4, 40], 'rtl_width_simulated': 4,
    'source_sha256': matrix.digest(source), 'reference_verilog_sha256': matrix.digest(reference),
    'reference_verilog_is_exact_source_literal': True, 'binary_sha256': sha, 'testbench_sha256': matrix.digest(tb),
    'model_rtl_sha256': matrix.digest(work / 'pin-model-4.sv')})

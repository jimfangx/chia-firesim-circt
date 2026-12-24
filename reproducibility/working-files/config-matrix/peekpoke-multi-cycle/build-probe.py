from pathlib import Path
import json
import shlex
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
build = ROOT / '.local/goldengate-circt-tests'
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

commands = subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja', '-t', 'commands',
                                    'goldengate-peek-poke-cycle-test'], cwd=build, text=True).splitlines()
test_source = 'test/Transforms/PeekPokeCycleEngineTest.cpp'
compile_line = next(c for c in commands if test_source in c and ' -c ' in c)
compile_cmd = shlex.split(compile_line)
source = ROOT / 'sims/firesim/sim/goldengate-circt/test/Support/PeekPokeMultiPortProbe.cpp'
old_source = compile_cmd[compile_cmd.index('-c') + 1]
old_object = compile_cmd[compile_cmd.index('-o') + 1]
new_object = str(work / 'probe.o')
compile_cmd = [str(source) if x == old_source else new_object if x == old_object else x for x in compile_cmd]
for flag in ['-MF', '-MT']:
    if flag in compile_cmd:
        compile_cmd[compile_cmd.index(flag) + 1] = str(work / 'probe.o.d') if flag == '-MF' else new_object
line = next(c for c in commands if ' -o goldengate-peek-poke-cycle-test ' in c)
tokens = shlex.split(line)
link_cmd = tokens[tokens.index('/usr/bin/c++'):]
if '&&' in link_cmd:
    link_cmd = link_cmd[:link_cmd.index('&&')]
link_cmd[link_cmd.index('-o') + 1] = str(work / 'probe')
link_cmd = [new_object if x == old_object else x for x in link_cmd]
link_cmd = [x for x in link_cmd if not x.startswith('-Wl,--dependency-file=')]
for name, cmd in [('compile', compile_cmd), ('link', link_cmd)]:
    with (work / ('probe-' + name + '.log')).open('w') as log:
        result = subprocess.run(cmd, cwd=build, stdout=log, stderr=subprocess.STDOUT)
    print('Engine exporter', name, result.returncode, flush=True)
    if result.returncode:
        print((work / ('probe-' + name + '.log')).read_text()[-4000:])
        raise SystemExit(result.returncode)
probe = work / 'probe'
probe_hash = matrix.digest(probe)
runs = []
for case in ['gpio', 'wide-signed', 'reset-only']:
    key = ROOT / '.local/config-matrix/gpio-peekpoke-frontend' / ('source-reference-' + case) / 'key.json'
    ir = work / ('engine-' + case + '.mlir')
    cmd = [str(probe), str(key), str(ir)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    cmd = [str(ROOT / '.conda-env/riscv-tools/bin/firtool'), '--format=mlir', str(ir), '-o', str(work / ('engine-' + case + '.sv'))]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-4000:]
    runs.append({'case': case, 'key_sha256': matrix.digest(key), 'ir_sha256': matrix.digest(ir),
                 'rtl_sha256': matrix.digest(work / ('engine-' + case + '.sv'))})
assert matrix.digest(probe) == probe_hash
matrix.write_json(work / 'probe-build.json', {'compile': compile_cmd, 'link': link_cmd,
                  'source_sha256': matrix.digest(source), 'probe_sha256': probe_hash, 'runs': runs})

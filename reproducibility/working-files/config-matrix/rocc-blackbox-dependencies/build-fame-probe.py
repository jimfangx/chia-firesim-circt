from pathlib import Path
import hashlib, json, shlex, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
build = root / '.local/goldengate-circt-tests'
source = root / '.local/config-matrix/cva6-blackbox/emit-fame-catalogue-probe.cpp'
ninja = '/opt/Xilinx/2025.2/Vitis/bin/ninja'
commands = subprocess.check_output([ninja, '-t', 'commands', 'goldengate-circt'], cwd=build, text=True).splitlines()
compile = shlex.split(next(s for s in commands if ' -c ' in s and '/tools/goldengate.cpp' in s))
compile[compile.index('-c') + 1] = str(source)
compile[compile.index('-o') + 1] = str(out / 'fame-probe.o')
link = shlex.split(commands[-1])[2:-2]
link = [s for s in link if not s.startswith('-Wl,--dependency-file=')]
link = [str(out / 'fame-probe.o') if s == 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' else s for s in link]
binary = out / 'emit-fame-probe'
assert not binary.exists()
link[link.index('-o') + 1] = str(binary)
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
before = digest(source)
record = {'commands': [compile, link], 'source': str(source), 'source_sha256': before}
with (out / 'fame-probe-build.log').open('w') as log:
    for command in [compile, link]:
        run = subprocess.run(command, cwd=build, stdout=log, stderr=subprocess.STDOUT)
        if run.returncode: break
record.update(returncode=run.returncode, source_unchanged=digest(source) == before)
assert record['source_unchanged']
if run.returncode == 0: record['binary_sha256'] = digest(binary)
(out / 'fame-probe-build.json').write_text(json.dumps(record, indent=2) + '\n')
print('RoCC FAME probe build terminal', run.returncode, flush=True)
raise SystemExit(run.returncode)

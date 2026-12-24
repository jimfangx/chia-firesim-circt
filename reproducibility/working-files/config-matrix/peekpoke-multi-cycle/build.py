from pathlib import Path
import datetime
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

source = ROOT / 'sims/firesim/sim/goldengate-circt'
build = ROOT / '.local/goldengate-circt-tests'
paths = [p for p in source.rglob('*') if p.is_file() and
         (p.suffix in ['.cpp', '.h', '.cmake'] or p.name == 'CMakeLists.txt' or '/test/Inputs/VitisShim/' in str(p))]
before = {str(p): matrix.digest(p) for p in paths}
protected = {str(p): matrix.digest(p) for p in [build / 'goldengate-print-binding-test', ROOT / '.classpath_cache/firechip.jar']}
command = [str(ROOT / '.conda-env/bin/cmake'), '--build', str(build), '--target',
           'goldengate-circt', 'goldengate-peek-poke-cycle-test', '--parallel', '2']
record = {'command': command, 'source_sha256': before, 'protected_sha256': protected,
          'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
matrix.write_json(work / 'build-start.json', record)
with (work / 'build.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=result.returncode,
              sources_unchanged=all(matrix.digest(p) == h for p, h in before.items()),
              protected_preserved=all(matrix.digest(p) == h for p, h in protected.items()),
              completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
if result.returncode == 0:
    record['binary_sha256'] = {str(build / n): matrix.digest(build / n)
                              for n in ['goldengate-circt', 'goldengate-peek-poke-cycle-test']}
matrix.write_json(work / 'build.json', record)
print('PeekPoke multi-cycle CMake', result.returncode, flush=True)
if result.returncode:
    print((work / 'build.log').read_text()[-6500:], flush=True)
assert result.returncode == 0 and record['sources_unchanged'] and record['protected_preserved']

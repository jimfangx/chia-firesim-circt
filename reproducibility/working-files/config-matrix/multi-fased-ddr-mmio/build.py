from pathlib import Path
import datetime
import hashlib
import json
import shutil
import subprocess

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-ddr-mmio'
cpp = root / 'sims/firesim/sim/goldengate-circt'
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
sources = {str(p.relative_to(cpp)): sha(p) for p in cpp.rglob('*') if p.is_file() and p.suffix in ['.h', '.cpp']}
command = [str(root / '.conda-env/bin/cmake'), '--build', str(root / '.local/goldengate-circt-tests'),
    '--target', 'goldengate-circt', 'goldengate-fased-frfcfs-multi-mmio-test', 'goldengate-fased-header-test', '--', '-j', '2']
with (work / 'build.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
(work / 'build-status.json').write_text(json.dumps(dict(returncode=result.returncode, command=command,
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), source_sha256=sources), indent=2) + '\n')
assert result.returncode == 0
for name, digest in sources.items():
    assert sha(cpp / name) == digest, name
for name, label in [('goldengate-circt', 'compiler'), ('goldengate-fased-frfcfs-multi-mmio-test', 'native-test'), ('goldengate-fased-header-test','header-test')]:
    path = root / '.local/goldengate-circt-tests' / name
    digest = sha(path); frozen = work / (label + '-' + digest)
    if not frozen.exists(): shutil.copy2(path, frozen)
    assert sha(frozen) == digest
    (work / (label + '.json')).write_text(json.dumps(dict(path=str(frozen), sha256=digest), indent=2) + '\n')
    print(label, digest, flush=True)

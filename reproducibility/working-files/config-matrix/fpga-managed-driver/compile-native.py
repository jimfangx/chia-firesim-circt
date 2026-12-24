from pathlib import Path
import json,subprocess,hashlib
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';old=json.loads((r/'.local/config-matrix/fpga-managed-shell/official-runs.json').read_text())['shell']['commands'][0];source=r/'sims/firesim/sim/goldengate-circt/lib/Support/FPGAManagedDriverHeader.cpp'
cmd=[a.replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-probe.cpp'),str(source)).replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-official.o'),str(w/'FPGAManagedDriverHeader.o')) for a in old]
with (w/'native-compile.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print('driver publisher',p.returncode,flush=True)
if p.returncode:print((w/'native-compile.log').read_text()[:5500],flush=True)
(w/'native-build.json').write_text(json.dumps({'command':cmd,'returncode':p.returncode,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()},indent=2)+'\n')
assert not p.returncode

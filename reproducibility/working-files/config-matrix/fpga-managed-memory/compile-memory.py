from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';old=json.loads((r/'.local/config-matrix/fpga-managed-complete-banks/commands.json').read_text())[0];cmd=[a.replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/probe.o'),str(w/'FASEDHostMemory.o')).replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/production-probe.cpp'),str(r/'sims/firesim/sim/goldengate-circt/lib/Transforms/FASEDHostMemory.cpp')) for a in old]
with (w/'implementation-compile.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print('memory implementation compile',p.returncode,flush=True)
if p.returncode:print((w/'implementation-compile.log').read_text()[-3500:])
assert p.returncode==0;(w/'implementation-build.json').write_text(json.dumps(dict(command=cmd,object_sha256=hashlib.sha256((w/'FASEDHostMemory.o').read_bytes()).hexdigest()),indent=2)+'\n')

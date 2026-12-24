from pathlib import Path
import subprocess,json,hashlib
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-routing';cmd=json.loads((w/'catalog-command.json').read_text())
with (w/'catalog-compile.log').open('w') as log:p=subprocess.run(cmd,cwd=r/'.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
print('catalog compile',p.returncode,flush=True);assert p.returncode==0
(w/'catalog-build.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,source_sha256=hashlib.sha256(Path(cmd[-1]).read_bytes()).hexdigest(),object_sha256=hashlib.sha256((w/'catalog.o').read_bytes()).hexdigest()),indent=2)+'\n')

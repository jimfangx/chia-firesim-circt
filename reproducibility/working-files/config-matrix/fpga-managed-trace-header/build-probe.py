from pathlib import Path
import json,subprocess,hashlib
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-header';commands=json.loads((w/'commands.json').read_text())
for label,cmd in zip(['probe-compile','probe-link'],commands):
 with (w/(label+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=r/'.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
 print(label,p.returncode,flush=True);assert p.returncode==0
(w/'build.json').write_text(json.dumps(dict(commands=commands,source_sha256=hashlib.sha256((w/'header-probe.cpp').read_bytes()).hexdigest(),binary_sha256=hashlib.sha256((w/'header-probe').read_bytes()).hexdigest()),indent=2)+'\n')

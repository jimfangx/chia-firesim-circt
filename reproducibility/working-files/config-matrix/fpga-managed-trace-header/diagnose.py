from pathlib import Path
import json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-header'
for stage,cmd in zip(['diagnose-compile','diagnose-link'],json.loads((w/'diagnose-commands.json').read_text())):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=r/'.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True);assert p.returncode==0
with (w/'diagnose.log').open('w') as log:p=subprocess.run([str(w/'diagnose-observation'),str(r/'.local/config-matrix/fpga-managed-trace-routing/production.mlir')],stdout=log,stderr=subprocess.STDOUT)
print((w/'diagnose.log').read_text()[-4000:]);assert p.returncode==0

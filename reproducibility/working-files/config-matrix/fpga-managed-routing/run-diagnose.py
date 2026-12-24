from pathlib import Path
import json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';b=r/'.local/goldengate-circt-tests';old=json.loads((w/'print-build.json').read_text());compile=[x.replace(str(w/'print-header-probe.cpp'),str(w/'diagnose-router.cpp')).replace(str(w/'print-probe.o'),str(w/'diagnose.o')) for x in old['commands'][1]];link=[x.replace(str(w/'print-probe.o'),str(w/'diagnose.o')) if x!=str(w/'print-header-probe') else str(w/'diagnose-router') for x in old['commands'][-1]]
for stage,cmd in [('diagnose-compile',compile),('diagnose-link',link)]:
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True);assert p.returncode==0
with (w/'diagnose.log').open('w') as log:p=subprocess.run([str(w/'diagnose-router'),str(w/'production.mlir')],stdout=log,stderr=subprocess.STDOUT)
print((w/'diagnose.log').read_text()[-6500:]);assert p.returncode==0

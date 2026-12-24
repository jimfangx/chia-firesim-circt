from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-interface';old=json.loads((r/'.local/config-matrix/fpga-managed-shell/official-runs.json').read_text())['shell']['commands'][0];rows={}
for name in ['MetasimInterfaceHeader','FPGAManagedInterfaceHeader']:
 source=r/'sims/firesim/sim/goldengate-circt/lib/Support'/(name+'.cpp');cmd=[a.replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-probe.cpp'),str(source)).replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-official.o'),str(w/(name+'.o'))) for a in old]
 with (w/(name+'-compile.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True)
 if p.returncode:print((w/(name+'-compile.log')).read_text()[-5000:],flush=True)
 assert p.returncode==0;rows[name]=dict(command=cmd,object_sha256=hashlib.sha256((w/(name+'.o')).read_bytes()).hexdigest())
(w/'manual-build.json').write_text(json.dumps(rows,indent=2)+'\n')

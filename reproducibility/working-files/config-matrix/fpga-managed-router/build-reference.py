from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-router';old=json.loads((r/'.local/config-matrix/fpga-managed-control/reference-scalac.json').read_text());cmd=old['command'][:-1];classes=w/'reference-classes';classes.mkdir(exist_ok=True);cmd[cmd.index('-d')+1]=str(classes)
sources=[r/'sims/firesim/sim/midas/src/main/scala/junctions/nasti.scala',r/'sims/firesim/sim/midas/src/main/scala/junctions/ReorderQueue.scala',r/'sims/firesim/sim/rocket-chip/src/main/scala/util/Arbiters.scala',r/'automation/config_matrix/reference/FPGAManagedControlRouterReference.scala'];cmd+=list(map(str,sources))
with (w/'reference-scalac.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'reference-scalac.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},runtime_classpath=str(classes)+':'+cmd[cmd.index('-classpath')+1]),indent=2)+'\n');print('reference scalac',p.returncode,flush=True);assert p.returncode==0

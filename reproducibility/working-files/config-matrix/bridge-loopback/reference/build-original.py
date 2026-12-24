from pathlib import Path
import json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent/'original';w.mkdir(exist_ok=True);sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
old=json.loads((r/'.local/config-matrix/host-id-reuse/reference-build.json').read_text())['command'];sources=[r/'sims/firesim/sim/midas/src/main/scala/midas/passes/fame/FAMEUtils.scala',r/'sims/firesim/sim/midas/src/main/scala/midas/passes/fame/FAMETransform.scala',r/'automation/config_matrix/reference/BridgeLoopbackReference.scala'];classes=w/'classes';classes.mkdir();cmd=old[:old.index('-d')]+['-d',str(classes)]+list(map(str,sources));before={str(p):matrix.digest(p)for p in sources}
for flag in ['-cp','-classpath']:
 for p in cmd[cmd.index(flag)+1].split(':'):before[p]=matrix.digest(p)
with(w/'compile.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
matrix.write_json(w/'compile.json',{'command':cmd,'returncode':run.returncode,'input_sha256':before});print('Original FIRRTL toolchain FAME reference compile',run.returncode,flush=True)
if run.returncode:print((w/'compile.log').read_text()[-4000:]);sys.exit(run.returncode)
frontend=cmd[cmd.index('-classpath')+1];proof=[]
for shape in ['zero','bit','signed','vector','nested','multi']:
 out=w/shape;cmd=[old[0],'-Xmx2G','-cp',str(classes)+':'+frontend,'midas.passes.fame.GenerateBridgeLoopbackReference',str(out),shape]
 with(w/(shape+'.log')).open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 proof.append({'shape':shape,'command':cmd,'returncode':run.returncode});matrix.write_json(w/'runs.json',proof);print('Original FAME bridge loopback reference',shape,run.returncode,flush=True)
 if run.returncode:print((w/(shape+'.log')).read_text()[-3500:]);sys.exit(run.returncode)
assert all(matrix.digest(p)==v for p,v in before.items())

from pathlib import Path
import json,subprocess,hashlib,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=json.loads((w.parent/'programming-reference/build.json').read_text());cmd=base['command'];cmd=cmd[:cmd.index('-d')];programming=w.parent/'programming-reference/classes';cmd[cmd.index('-classpath')+1]=str(programming)+':'+cmd[cmd.index('-classpath')+1]
classes=w/'reference-classes';classes.mkdir(exist_ok=True);source=r/'automation/config_matrix/reference/BankedFASEDDDRReference.scala';cmd+=['-d',str(classes),str(source)]
files={str(source):h(source)};files.update({str(p):h(p)for p in programming.rglob('*.class')});files.update(base['classpath_sha256']);assert all(h(p)==v for p,v in files.items())
with(w/'reference-build.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof={'command':cmd,'input_sha256':files,'returncode':run.returncode};(w/'reference-build.json').write_text(json.dumps(proof,indent=2)+'\n');print('Composed original banked timing reference build',run.returncode,flush=True)
if run.returncode:print((w/'reference-build.log').read_text()[-4000:]);sys.exit(run.returncode)
classpath=str(classes)+':'+cmd[cmd.index('-classpath')+1];runs=[]
for bits in [34,36]:
 out=w/f'reference-{bits}';command=[str(r/'.conda-env/lib/jvm/bin/java'),'-Xmx3G','-cp',classpath,'GenerateMultiFASEDDDRReference',str(out),'2','frfcfs-llc',str(bits)]
 with(w/f'reference-{bits}.log').open('w')as log:run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':command,'returncode':run.returncode});(w/'reference-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Original two-model banked timing',bits,run.returncode,flush=True)
 if run.returncode:print((w/f'reference-{bits}.log').read_text()[-3500:]);sys.exit(run.returncode)
assert all(h(p)==v for p,v in files.items())

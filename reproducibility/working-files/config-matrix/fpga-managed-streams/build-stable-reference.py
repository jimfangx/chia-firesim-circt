from pathlib import Path
import datetime,hashlib,json,subprocess
root=Path.cwd();work=root/'.local/config-matrix/fpga-managed-streams';old=json.loads((root/'.local/config-matrix/nitefury-streams/reference-scalac-queue.json').read_text());previous=old['command'];classes=work/'reference-classes-stable';classes.mkdir(exist_ok=True)
source_root=root/'sims/firesim/sim/midas';sources=[source_root/'src/main/scala/midas/widgets/Widget.scala',source_root/'src/main/scala/midas/widgets/Lib.scala',source_root/'src/main/scala/midas/core/StreamEngine.scala',source_root/'src/main/scala/midas/core/FPGAManagedStreamEngine.scala',source_root/'targetutils/src/main/scala/midas/Utils.scala',source_root/'targetutils/src/main/scala/midas/xdc/RAMStyleHint.scala',source_root/'targetutils/src/main/scala/midas/xdc/XDCAnnotation.scala',root/'automation/config_matrix/reference/FPGAManagedStreamsReference.scala']
command=previous[:previous.index('-d')+1]+[str(classes)]+list(map(str,sources))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (work/'reference-scalac-stable.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
record=dict(command=command,returncode=r.returncode,source_sha256={str(p):sha(p) for p in sources},classpath_sha256={p:sha(p) for p in command[command.index('-classpath')+1].split(':')},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='Compile complete FPGA-managed stream engine with zero-credit guard, full outgoing-queue flush-counter width and stable captured AXI requests, original Widget/MMIO and queue helpers with a boundary-only reference wrapper. No native port or source/native equivalence is claimed yet.')
(work/'reference-scalac-stable.json').write_text(json.dumps(record,indent=2)+'\n');assert r.returncode==0
classpath=str(classes)+':'+command[command.index('-classpath')+1];rows=[]
for label,p2p,depths in [('page-single',False,'128'),('page-multiple',False,'65,128,257'),('p2p-single',True,'3'),('p2p-multiple',True,'3,5,8'),('empty',False,''),('page-depth65',False,'65'),('page-depth257',False,'257'),('p2p-depth2',True,'2')]:
 out=work/'reference-stable'/label;out.mkdir(parents=True,exist_ok=True);cmd=[command[0],'-Xmx3G','-cp',classpath,'GenerateFPGAManagedStreamsReference',str(out),str(p2p).lower(),depths]
 with (out/'generation.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 row=dict(label=label,command=cmd,returncode=r.returncode,products={p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.fir','.json','.h']});(out/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,r.returncode,flush=True)
(work/'reference-generations-stable.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['returncode']==0 for r in rows)

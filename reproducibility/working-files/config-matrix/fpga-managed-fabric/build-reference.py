from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-fabric';old=json.loads((r/'.local/config-matrix/fpga-managed-streams/reference-scalac-stable.json').read_text());previous=old['command'];wrapper=r/'automation/config_matrix/reference/FPGAManagedFabricReference.scala';rocket=r/'sims/firesim/sim/rocket-chip/src/main/scala';sources=[rocket/'amba/axi4/Xbar.scala',rocket/'amba/axi4/Buffer.scala',rocket/'amba/axi4/IdIndexer.scala',rocket/'tilelink/Arbiter.scala',wrapper]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
classes=w/'reference-classes-current-source';classes.mkdir(exist_ok=True);prefix=previous[:previous.index('-d')+1];cmd=prefix+[str(classes)]+list(map(str,sources))
with (w/'current-source-scalac.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
record=dict(command=cmd,returncode=p.returncode,source_sha256={str(p):sha(p) for p in sources});(w/'current-source-scalac.json').write_text(json.dumps(record,indent=2)+'\n');fresh=p.returncode==0
if not fresh:
 classes=w/'reference-classes-frozen-backend';classes.mkdir(exist_ok=True);cmd=prefix+[str(classes),str(wrapper)]
 with (w/'frozen-backend-scalac.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0
record=dict(command=cmd,returncode=0,current_local_library_sources_compiled=fresh,scope='Independent original AXI4Buffer/AXI4Xbar/AXI4IdIndexer library chain; wrapper contains no fabric equations. Library source compatibility attempt and exact cached backend jar hashes retained separately.',wrapper_sha256=sha(wrapper),classpath_sha256={p:sha(p) for p in cmd[cmd.index('-classpath')+1].split(':')},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'reference-scalac.json').write_text(json.dumps(record,indent=2)+'\n');print('reference compile; fresh library source',fresh,flush=True)
cp=str(classes)+':'+cmd[cmd.index('-classpath')+1];rows=[]
for label,count,address,ids in [('single',1,64,4),('triple',3,64,4),('triple-echo',3,22,1),('zero-id',3,22,0),('seventeen',17,64,4)]:
 out=w/'reference'/label;out.mkdir(parents=True,exist_ok=True);command=[cmd[0],'-Xmx3G','-cp',cp,'GenerateFPGAManagedFabricReference',str(out),str(count),str(address),str(ids)]
 with (out/'generation.log').open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 row=dict(label=label,command=command,returncode=p.returncode,products={p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.fir','.json']});(out/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,p.returncode,flush=True)
(w/'reference-generations.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(x['returncode']==0 for x in rows)

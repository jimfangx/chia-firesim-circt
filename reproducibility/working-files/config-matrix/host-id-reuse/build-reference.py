from pathlib import Path
import json,subprocess,hashlib,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();old=json.loads((r/'.local/config-matrix/multi-fased-xbar/reference-scalac.json').read_text());cmd=old['command'];base=r/'sims/firesim/sim/rocket-chip/src/main/scala';sources=[base/'amba/axi4/Xbar.scala',base/'amba/axi4/Buffer.scala',base/'amba/axi4/IdIndexer.scala',base/'amba/axi4/UserYanker.scala',base/'tilelink/Arbiter.scala',r/'automation/config_matrix/reference/HostIDReuseReference.scala'];classes=w/'reference-classes';classes.mkdir(exist_ok=True);command=cmd[:cmd.index('-d')]+['-d',str(classes)]+list(map(str,sources));inputs={str(p):h(p)for p in sources};inputs.update({str(Path(p)):h(p)for p in command[command.index('-classpath')+1].split(':')});proof={'command':command,'input_sha256':inputs}
with(w/'reference-build.log').open('w')as log:run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
proof['returncode']=run.returncode;(w/'reference-build.json').write_text(json.dumps(proof,indent=2)+'\n');print('Unmodified original ID indexer/yanker reference build',run.returncode,flush=True)
if run.returncode:print((w/'reference-build.log').read_text()[-5000:]);sys.exit(run.returncode)
cp=str(classes)+':'+command[command.index('-classpath')+1];runs=[]
cases=[('quad-2ch-index4-cap8',[4]*4,[1]*4,2,31,6,4,8),('quad-1ch-index0-cap3',[4]*4,[1]*4,1,31,6,0,3),('hetero-3ch-index4-cap8',[2,5,1],[2,3,5],3,31,6,4,8),('noecho-1ch-index4-cap3',[2],[1],1,31,6,4,3),('quad-2ch-index1-cap1',[4]*4,[1]*4,2,31,6,1,1),('quad-4ch-index0-cap2',[4]*4,[1]*4,4,31,1,0,2)]
for label,ids,flights,channels,addr,physical,indexed,cap in cases:
 out=w/'reference'/label;c=[command[0],'-Xmx2G','-cp',cp,'GenerateHostIDReuseReference',str(out),','.join(map(str,ids)),','.join(map(str,flights)),str(channels),str(addr),str(physical),str(indexed),str(cap)];out.mkdir(parents=True,exist_ok=True)
 with(out/'generation.log').open('w')as log:run=subprocess.run(c,stdout=log,stderr=subprocess.STDOUT)
 row={'label':label,'id_bits':ids,'flights':flights,'channels':channels,'address_bits':addr,'physical_id_bits':physical,'indexed_id_bits':indexed,'cap':cap,'command':c,'returncode':run.returncode};runs.append(row);(w/'reference-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Original ID reuse reference',label,run.returncode,flush=True)
 if run.returncode:print((out/'generation.log').read_text()[-4000:]);sys.exit(run.returncode)
assert all(h(p)==v for p,v in inputs.items())

from pathlib import Path
import json,subprocess,hashlib,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
old=json.loads((w.parent.parent/'fcfs-llc/reference-scalac-complete.json').read_text());cmd=old['command'];sources=[Path(p)for p in cmd[cmd.index('-d')+2:]]
remap={'LastLevelCache.scala':w.parent/'upstream/LastLevelCache.scala','TimingModel.scala':w.parent/'upstream/TimingModel.scala','FASEDMemoryTimingModel.scala':w.parent/'upstream/FASEDMemoryTimingModel.scala','FASEDTargetConfigs.scala':w.parent.parent/'upstream/FASEDTargetConfigs.scala','FCFSLLCProgrammingReference.scala':r/'automation/config_matrix/reference/BankedLLCProgrammingReference.scala'}
sources=[remap.get(p.name,p)for p in sources]+[r/'sims/firesim/sim/midas/src/main/scala/midas/models/dram/FRFCFSModel.scala']
classes=w/'classes';classes.mkdir(exist_ok=True);command=cmd[:cmd.index('-d')]+['-d',str(classes)]+list(map(str,sources))
metadata={'command':command,'source_sha256':{str(p):h(p)for p in sources},'classpath_sha256':old['classpath_sha256']}
assert all(h(p)==v for p,v in old['classpath_sha256'].items())
with(w/'build.log').open('w')as log:run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
metadata['returncode']=run.returncode;(w/'build.json').write_text(json.dumps(metadata,indent=2)+'\n');print('Banked source programming reference build',run.returncode,flush=True)
if run.returncode:print((w/'build.log').read_text()[-4500:]);sys.exit(run.returncode)
classpath=str(classes)+':'+command[command.index('-classpath')+1];runs=[]
for bits in [34,36]:
 out=w/str(bits);out.mkdir(exist_ok=True);c=[str(r/'.conda-env/lib/jvm/bin/java'),'-Xmx2G','-cp',classpath,'GenerateBankedLLCProgrammingReference',str(out),str(bits)]
 with(w/f'run-{bits}.log').open('w')as log:run=subprocess.run(c,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':c,'returncode':run.returncode});(w/'runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Source programming schema',bits,run.returncode,flush=True)
 if run.returncode:print((w/f'run-{bits}.log').read_text()[-4000:]);sys.exit(run.returncode)

from pathlib import Path
import json,subprocess,hashlib,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;p=json.loads((w.parent/'fcfs-llc/reference-scalac-complete.json').read_text());cmd=p['command'];sources=[w/'upstream/LastLevelCache.scala',r/'automation/config_matrix/reference/BankedLLCReference.scala'];base=cmd[:cmd.index('-d')];classes=w/'reference-classes';classes.mkdir(exist_ok=True);command=base+['-d',str(classes)]+list(map(str,sources));h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();metadata={'command':command,'source_sha256':{str(p):h(p)for p in sources},'classpath_sha256':p['classpath_sha256']}
with(w/'reference-build.log').open('w')as log:run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
metadata['returncode']=run.returncode;(w/'reference-build.json').write_text(json.dumps(metadata,indent=2)+'\n');print('Pinned upstream banked LLC reference compile',run.returncode,flush=True)
if run.returncode:print((w/'reference-build.log').read_text()[-3500:]);sys.exit(run.returncode)
classpath=str(classes)+':'+command[command.index('-classpath')+1];runs=[]
for addr,ids,banks,sets in [(35,4,1,4096),(35,4,2,2048),(40,5,4,1024)]:
 out=w/f'reference-{banks}banks';c=[str(r/'.conda-env/lib/jvm/bin/java'),'-Xmx3G','-cp',classpath,'GenerateBankedLLCReference',str(out),str(addr),str(ids),str(banks),str(sets)]
 with(w/f'reference-{banks}banks.log').open('w')as log:run=subprocess.run(c,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':c,'returncode':run.returncode,'addrBits':addr,'idBits':ids,'banks':banks,'sets':sets});(w/'reference-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Original banked LLC',banks,run.returncode,flush=True)
 if run.returncode:print((w/f'reference-{banks}banks.log').read_text()[-3500:]);sys.exit(run.returncode)

from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-mmio';old=json.loads((root/'.local/config-matrix/multi-fased-token/reference-scalac.json').read_text());cmd=old['command'];source=['sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala','sims/firesim/sim/midas/src/main/scala/midas/widgets/Lib.scala','sims/firesim/sim/midas/src/main/scala/midas/models/dram/Util.scala','sims/firesim/sim/midas/src/main/scala/midas/models/dram/TimingModel.scala','sims/firesim/sim/midas/src/main/scala/midas/models/dram/LatencyBandwidthPipe.scala','automation/config_matrix/reference/MultiFASEDTimingReference.scala','sims/firesim/sim/midas/src/main/scala/midas/models/dram/FASEDMemoryTimingModel.scala','automation/config_matrix/reference/MultiFASEDMMIOReference.scala'];classes=w/'reference-classes';classes.mkdir(exist_ok=True);cmd=cmd[:cmd.index('-d')+1]+[str(classes)]+[str(root/s) for s in source]
with (w/'reference-scalac.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'reference-scalac.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode,'source_sha256':{s:hashlib.sha256((root/s).read_bytes()).hexdigest() for s in source}},indent=2)+'\n');assert r.returncode==0
cp=str(classes)+':'+cmd[cmd.index('-classpath')+1];rows=[]
for count,base in [(2,16),(4,32),(8,16),(8,32)]:
 out=w/'reference'/f'count{count}-base{base}';out.mkdir(parents=True,exist_ok=True);command=[cmd[0],'-Xmx2G','-cp',cp,'GenerateMultiFASEDMMIOReference',str(out),str(count),str(base)]
 with (out/'generation.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 rows.append({'count':count,'base':base,'command':command,'returncode':r.returncode});print(count,base,r.returncode,flush=True)
(w/'reference-generations.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['returncode']==0 for r in rows)

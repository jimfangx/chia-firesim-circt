from pathlib import Path
import json,subprocess,hashlib
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-token';previous=json.loads((root/'.local/config-matrix/multi-tsi/reference-scalac.json').read_text());cmd=previous['command'];cmd=cmd[:cmd.index('-d')+1]+[str(w/'reference-classes'),str(root/'sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala'),str(root/'sims/firesim/sim/midas/src/main/scala/midas/widgets/Lib.scala'),str(w/'FASEDTokenCounterReference.scala')];(w/'reference-classes').mkdir(exist_ok=True)
with (w/'reference-scalac.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'reference-scalac.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode},indent=2)+'\n');assert r.returncode==0
classpath=str(w/'reference-classes')+':'+cmd[cmd.index('-classpath')+1];rows=[]
for count,base in [(2,16),(4,32),(8,16),(8,32)]:
 output=w/'reference'/f'count{count}-base{base}';output.mkdir(parents=True,exist_ok=True);command=[cmd[0],'-Xmx2G','-cp',classpath,'GenerateMultiFASEDTokenCounterReference',str(output),str(count),str(base)]
 with (output/'generation.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 rows.append({'count':count,'base':base,'command':command,'returncode':r.returncode});print(count,base,r.returncode,flush=True)
(w/'reference-generations.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['returncode']==0 for r in rows)

from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';old=json.loads((root/'.local/config-matrix/multi-fased-host/reference-scalac.json').read_text());cmd=old['command'];sources=['sims/firesim/sim/rocket-chip/src/main/scala/amba/axi4/Xbar.scala','sims/firesim/sim/rocket-chip/src/main/scala/amba/axi4/Buffer.scala','sims/firesim/sim/rocket-chip/src/main/scala/tilelink/Arbiter.scala','automation/config_matrix/reference/MultiFASEDXbarReference.scala'];classes=w/'reference-classes';classes.mkdir(exist_ok=True);cmd=cmd[:cmd.index('-d')+1]+[str(classes)]+[str(root/s) for s in sources]
with (w/'reference-scalac.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'reference-scalac.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode,'source_sha256':{s:hashlib.sha256((root/s).read_bytes()).hexdigest() for s in sources}},indent=2)+'\n');assert r.returncode==0
cp=str(classes)+':'+cmd[cmd.index('-classpath')+1];rows=[]
for count,channels in [(1,1),(2,1),(4,1),(8,1),(2,2),(4,2),(4,3),(8,4)]:
 out=w/'reference'/f'count{count}-{channels}ch';out.mkdir(parents=True,exist_ok=True);fir=out/'source.fir';command=[cmd[0],'-Xmx2G','-cp',cp,'GenerateMultiFASEDXbarReference',str(fir),str(count),str(channels)]
 with (out/'generation.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 row={'count':count,'channels':channels,'command':command,'returncode':r.returncode};rows.append(row);print(count,channels,r.returncode,flush=True)
 if r.returncode:break
 command=[str(root/'.conda-env/riscv-tools/bin/firtool'),str(fir),'--disable-all-randomization','--strip-debug-info','-o',str(out/'source.sv')]
 with (out/'lowering.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 row.update(lowering_command=command,lowering_returncode=r.returncode);print('lower',count,channels,r.returncode,flush=True)
 if r.returncode:break
(w/'reference-generations.json').write_text(json.dumps(rows,indent=2)+'\n');assert len(rows)==8 and all(r['returncode']==0 and r['lowering_returncode']==0 for r in rows)

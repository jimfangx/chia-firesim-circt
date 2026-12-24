from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
old=read(r/'.local/config-matrix/fpga-managed-control/reference-scalac.json');base=old['command'];cp=base[base.index('-classpath')+1];src=r/'automation/config_matrix/reference/FPGATopStreamSelectionReference.scala';results={}
for mode,top in [('local',r/'sims/firesim/sim/midas/src/main/scala/midas/core/FPGATop.scala'),('upstream',r/'.local/config-matrix/upstream-fpga-streams/FPGATop.scala')]:
 classes=w/('selection-'+mode+'-classes');classes.mkdir(exist_ok=True);cmd=base[:base.index('-d')+2];cmd[cmd.index('-d')+1]=str(classes);cmd += [str(top),str(src)]
 with (w/('selection-'+mode+'-scalac.log')).open('w') as out:p=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT)
 print(mode,'scalac',p.returncode,flush=True)
 if p.returncode:print((w/('selection-'+mode+'-scalac.log')).read_text()[-4500:],flush=True)
 assert p.returncode==0
 run=[base[0],'-Xmx2G','-cp',str(classes)+':'+cp,'midas.core.GenerateFPGATopStreamSelectionReference',str(w/('selection-'+mode+'.json'))];digest={str(q):sha(q) for q in classes.rglob('*.class')};(w/('selection-'+mode+'-run-start.json')).write_text(json.dumps(dict(command=run,class_sha256=digest),indent=2)+'\n')
 with (w/('selection-'+mode+'-run.log')).open('w') as out:p=subprocess.run(run,stdout=out,stderr=subprocess.STDOUT)
 print(mode,'run',p.returncode,flush=True)
 if p.returncode:print((w/('selection-'+mode+'-run.log')).read_text()[-4500:],flush=True)
 assert p.returncode==0
 assert all(sha(q)==h for q,h in digest.items());results[mode]=dict(compile=cmd,run=run,returncode=p.returncode,source_sha256={str(top):sha(top),str(src):sha(src)},class_sha256=digest,output_sha256=sha(w/('selection-'+mode+'.json')))
(w/'stream-selection-build.json').write_text(json.dumps(dict(results=results,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

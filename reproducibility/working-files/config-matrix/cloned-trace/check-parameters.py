from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/cloned-trace';base=Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2/org/scala-lang');boot=':'.join(str(base/p/'2.13.10'/(p+'-2.13.10.jar')) for p in ['scala-compiler','scala-library','scala-reflect']);out=w/'probe-classes';out.mkdir(exist_ok=True);java=str(r/'.conda-env/lib/jvm/bin/java');frontend=r/'.local/config-matrix/multi-tsi/frontend.jar';assert json.loads((w/'scalac.json').read_text())['returncode']==0
cmd=[java,'-cp',boot,'scala.tools.nsc.Main','-classpath',str(frontend),'-d',str(out),str(w/'CheckClonedTrace.scala')]
with (w/'probe-scalac.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print('probe scalac',p.returncode,flush=True);assert p.returncode==0;rows=[]
for label,cp,args in [('before',str(out)+':'+str(frontend),[]),('after',str(out)+':'+str(w/'classes')+':'+str(frontend),['--expect-fixed'])]:
 cmd=[java,'-Xmx2G','-cp',cp,'CheckClonedTrace']+args
 with (w/(label+'-parameters.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 row=dict(label=label,command=cmd,returncode=p.returncode);(w/(label+'-parameters.json')).write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,p.returncode,flush=True);assert p.returncode==0
paths=[w/'CheckClonedTrace.scala',Path(__file__),w/'scalac.json',frontend,r/'generators/chipyard/src/main/scala/config/fragments/TileFragments.scala',w/'TileFragments.before.scala'];(w/'parameter-verification.json').write_text(json.dumps(dict(passed=True,rows=rows,evidence_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},scope='Original versus recursively enabled/disabled clone parameters on five real configurations. Only BOOM trace flags and TracePortKey change; complete normalized tile/crossing parameters and tile identities compare equal.',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

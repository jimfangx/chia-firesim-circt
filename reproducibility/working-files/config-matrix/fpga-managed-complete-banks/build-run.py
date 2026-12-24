from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-complete-banks';b=r/'.local/goldengate-circt-tests';commands=json.loads((w/'commands.json').read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
cmake=json.loads((w/'cmake-build.json').read_text());assert cmake['returncode']==0 and cmake['unchanged_during_build']
for name,digest in cmake['source_sha256'].items():assert sha(name)==digest,name
for stage,cmd in zip(['compile','link'],commands):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode: print((w/(stage+'.log')).read_text()[-5000:],flush=True)
 assert p.returncode==0
binary=sha(w/'production-probe');objects={str(b/a if not Path(a).is_absolute() else Path(a)):sha(b/a if not Path(a).is_absolute() else Path(a)) for a in commands[1] if a.endswith('.o')}
(w/'build.json').write_text(json.dumps(dict(commands=commands,binary_sha256=binary,source_sha256={str(w/'production-probe.cpp'):sha(w/'production-probe.cpp')},object_sha256=objects),indent=2)+'\n')
for name,digest in cmake['source_sha256'].items():assert sha(name)==digest,name
old=json.loads((r/'.local/config-matrix/fpga-managed-routing/production-run.json').read_text());cmd=old['command'].copy();cmd[0]=str(w/'production-probe');cmd[-1]=str(w/'production')
(w/'run-start.json').write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=old['input_sha256'],started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/'production-probe')==binary,input_sha256=old['input_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print((w/'run.log').read_text()[-5000:],flush=True);assert p.returncode==0

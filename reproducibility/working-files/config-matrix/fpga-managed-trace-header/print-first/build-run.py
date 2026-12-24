from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-header/print-first';base=r/'.local/config-matrix/fpga-managed-routing';b=r/'.local/goldengate-circt-tests';commands=json.loads((w/'commands.json').read_text());sources=[w/'production-probe.cpp',r/'sims/firesim/sim/goldengate-circt/lib/Transforms/TracerVTriggerConfig.cpp'];hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
for stage,cmd in zip(['compile','link'],commands):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True);assert p.returncode==0
(w/'build.json').write_text(json.dumps(dict(commands=commands,binary_sha256=hashlib.sha256((w/'production-probe').read_bytes()).hexdigest(),source_sha256=hashes),indent=2)+'\n')
old=json.loads((base/'production-run.json').read_text());cmd=old['command'].copy();cmd[0]=str(w/'production-probe');cmd[-1]=str(w/'production')
with (w/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=hashlib.sha256((w/'production-probe').read_bytes()).hexdigest(),input_sha256=old['input_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print((w/'run.log').read_text()[-2500:],flush=True);assert p.returncode==0

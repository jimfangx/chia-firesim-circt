from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';b=r/'.local/goldengate-circt-tests';old=json.loads((r/'.local/config-matrix/fpga-managed-memory/production-official-build.json').read_text())['commands'];cmds=[[a.replace(str(r/'.local/config-matrix/fpga-managed-memory/memory-probe.cpp'),str(w/'shell-probe.cpp')).replace(str(r/'.local/config-matrix/fpga-managed-memory/production.o'),str(w/'probe.o')).replace(str(r/'.local/config-matrix/fpga-managed-memory/memory-probe-official'),str(w/'shell-probe')) for a in cmd] for cmd in old]
for i,a in enumerate(cmds[1]):
 if a=='CMakeFiles/goldengate-circt.dir/lib/Support/FPGAManagedWidgetHeaders.cpp.o':cmds[1][i]=str(w/'FPGAManagedWidgetHeaders.o')
cmds[1].append(str(w/'FPGAManagedTopShell.o'));sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for stage,cmd in zip(['compile','link'],cmds):
 with (w/('probe-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print('probe',stage,p.returncode,flush=True)
 if p.returncode:print((w/('probe-'+stage+'.log')).read_text()[-4500:],flush=True)
 assert p.returncode==0
(w/'probe-build.json').write_text(json.dumps(dict(commands=cmds,binary_sha256=sha(w/'shell-probe')),indent=2)+'\n');binary=sha(w/'shell-probe');cmd=[str(w/'shell-probe'),str(r/'.local/config-matrix/fpga-managed-memory/production-official.mlir'),str(w/'production')];(w/'run-start.json').write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=sha(cmd[1]),started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print((w/'run.log').read_text()[-6000:],flush=True);(w/'run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/'shell-probe')==binary,input_sha256=sha(cmd[1]),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert p.returncode==0

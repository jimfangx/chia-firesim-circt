from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-interface';b=r/'.local/goldengate-circt-tests';old=json.loads((r/'.local/config-matrix/fpga-managed-shell/official-runs.json').read_text())['shell']['commands'];cmds=[[a.replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-probe.cpp'),str(w/'interface-probe.cpp')).replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-official.o'),str(w/'probe.o')).replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-official-probe'),str(w/'interface-probe')) for a in cmd] for cmd in old]
for i,a in enumerate(cmds[1]):
 if a=='CMakeFiles/goldengate-circt.dir/lib/Support/MetasimInterfaceHeader.cpp.o':cmds[1][i]=str(w/'MetasimInterfaceHeader.o')
cmds[1].append(str(w/'FPGAManagedInterfaceHeader.o'));sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for stage,cmd in zip(['compile','link'],cmds):
 with (w/('manual-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode:print((w/('manual-'+stage+'.log')).read_text()[-5000:],flush=True)
 assert p.returncode==0
binary=sha(w/'interface-probe');runs={}
for name,source,bits in [('control25',r/'.local/config-matrix/fpga-managed-memory/production-official.mlir',25),('vitis',r/'.local/config-matrix/fpga-managed-shell/official-vitis-memory.mlir',12)]:
 cmd=[str(w/'interface-probe'),str(source),str(w/('manual-'+name)),str(bits)];(w/(name+'-manual-start.json')).write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=sha(source),started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
 with (w/(name+'-manual-run.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True);print((w/(name+'-manual-run.log')).read_text()[-5000:],flush=True);runs[name]=dict(command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/'interface-probe')==binary,input_sha256=sha(source));(w/'manual-runs.json').write_text(json.dumps(runs,indent=2)+'\n');assert p.returncode==0

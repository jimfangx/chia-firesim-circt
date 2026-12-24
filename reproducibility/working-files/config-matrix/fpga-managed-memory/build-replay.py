from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';b=r/'.local/goldengate-circt-tests';old=json.loads((r/'.local/config-matrix/fpga-managed-widget-headers/commands-official.json').read_text());cmds=[[a.replace('/fpga-managed-widget-headers/','/fpga-managed-memory/').replace('header-probe.cpp','memory-probe.cpp').replace('/header-probe','/memory-probe') for a in cmd] for cmd in old]
for i,a in enumerate(cmds[1]):
 if a=='CMakeFiles/goldengate-circt.dir/lib/Transforms/FASEDHostMemory.cpp.o':cmds[1][i]=str(w/'FASEDHostMemory.o')
 elif a.startswith('CMakeFiles/goldengate-circt.dir/lib/Support/') and Path(a).name in [name+'.cpp.o' for name in ['SimulationMasterHeader','ClockBridgeHeader','ResetPulseHeader','UARTHeader','PeekPokeHeader','BlockDevHeader','LoadMemHeader','TSIHeader','FASEDHeader','FPGAManagedWidgetHeaders']]:cmds[1][i]=str(w/Path(a).name.replace('.cpp.o','.o'))
(w/'commands-manual.json').write_text(json.dumps(cmds,indent=2)+'\n')
for stage,cmd in zip(['probe-compile','probe-link'],cmds):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode:print((w/(stage+'.log')).read_text()[-3500:],flush=True)
 assert p.returncode==0
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();binary=sha(w/'memory-probe');cmd=[str(w/'memory-probe'),str(r/'.local/config-matrix/fpga-managed-complete-banks/production.mlir'),str(w/'production')];(w/'run-start.json').write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=sha(cmd[1]),started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print((w/'run.log').read_text()[-3500:],flush=True);(w/'run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/'memory-probe')==binary,input_sha256=sha(cmd[1]),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert p.returncode==0

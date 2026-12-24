from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-widget-headers';b=r/'.local/goldengate-circt-tests';old=json.loads((r/'.local/config-matrix/fpga-managed-complete-banks/commands.json').read_text());cmds=[[a.replace('/fpga-managed-complete-banks/','/fpga-managed-widget-headers/').replace('production-probe.cpp','header-probe.cpp').replace('/production-probe','/header-probe') for a in cmd] for cmd in old];names=['SimulationMasterHeader','ClockBridgeHeader','ResetPulseHeader','UARTHeader','PeekPokeHeader','BlockDevHeader','LoadMemHeader']
for i,a in enumerate(cmds[1]):
 if a.startswith('CMakeFiles/goldengate-circt.dir/lib/Support/') and Path(a).name in [n+'.cpp.o' for n in names]:cmds[1][i]=str(w/(Path(a).name.replace('.cpp.o','.o')))
cmds[1].insert(cmds[1].index('-o'),str(w/'FPGAManagedWidgetHeaders.o'))
(w/'commands-manual.json').write_text(json.dumps(cmds,indent=2)+'\n')
for stage,cmd in zip(['probe-compile','probe-link'],cmds):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode:print((w/(stage+'.log')).read_text()[-4000:],flush=True)
 assert p.returncode==0
binary=hashlib.sha256((w/'header-probe').read_bytes()).hexdigest();cmd=[str(w/'header-probe'),str(r/'.local/config-matrix/fpga-managed-complete-banks/production.mlir'),str(r/'.local/config-matrix/fpga-managed-complete-banks/legacy-reference/post-fame-fased-control.mlir'),str(r/'.local/config-matrix/fpga-managed-seven-banks/production.mlir'),str(w/'drivers'),str(r/'.local/config-matrix/fpga-managed-complete-banks/production.regions.tsv')]
(w/'run-start.json').write_text(json.dumps(dict(command=cmd,binary_sha256=binary,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print((w/'run.log').read_text()[-5000:],flush=True);(w/'run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert p.returncode==0

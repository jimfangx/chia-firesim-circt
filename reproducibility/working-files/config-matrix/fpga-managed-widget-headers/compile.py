from pathlib import Path
import concurrent.futures,hashlib,json,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-widget-headers';s=r/'sims/firesim/sim/goldengate-circt/lib/Support';template=json.loads((r/'.local/config-matrix/fpga-managed-complete-banks/commands.json').read_text())[0];names=['SimulationMasterHeader','ClockBridgeHeader','ResetPulseHeader','UARTHeader','PeekPokeHeader','BlockDevHeader','LoadMemHeader','FPGAManagedWidgetHeaders'];names=[n for n in names if not sys.argv[1:] or n in sys.argv[1:]];commands=[]
for name in names:
 cmd=[a.replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/probe.o'),str(w/(name+'.o'))).replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/production-probe.cpp'),str(s/(name+'.cpp'))) for a in template];commands.append(cmd)
(w/'compile-commands.json').write_text(json.dumps(commands,indent=2)+'\n')
def run(pair):
 name,cmd=pair
 with (w/(name+'-compile.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True)
 if p.returncode:print((w/(name+'-compile.log')).read_text()[-4000:],flush=True)
 return p.returncode
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(run,zip(names,commands)))
assert not any(codes)
(w/'implementation-build.json').write_text(json.dumps(dict(passed=True,commands=commands,objects={str(w/(name+'.o')):hashlib.sha256((w/(name+'.o')).read_bytes()).hexdigest() for name in names}),indent=2)+'\n')

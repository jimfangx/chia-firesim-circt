from pathlib import Path
import concurrent.futures,json,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';s=r/'sims/firesim/sim/goldengate-circt/lib/Support';template=json.loads((r/'.local/config-matrix/fpga-managed-complete-banks/commands.json').read_text())[0];names=['SimulationMasterHeader','ClockBridgeHeader','ResetPulseHeader','UARTHeader','PeekPokeHeader','BlockDevHeader','LoadMemHeader','TSIHeader','FASEDHeader','FPGAManagedWidgetHeaders'];names=[n for n in names if not sys.argv[1:] or n in sys.argv[1:]]
def run(name):
 cmd=[a.replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/probe.o'),str(w/(name+'.o'))).replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/production-probe.cpp'),str(s/(name+'.cpp'))) for a in template]
 with (w/(name+'-compile.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True)
 if p.returncode:print((w/(name+'-compile.log')).read_text()[-4000:],flush=True)
 return p.returncode
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(run,names))
assert not any(codes)

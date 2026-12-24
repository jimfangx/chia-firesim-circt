from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';b=r/'.local/goldengate-circt-tests';old=json.loads((w/'production-build.json').read_text());commands=[]
for label,source in [('engine',r/'sims/firesim/sim/goldengate-circt/lib/Transforms/FPGAManagedStreamEngine.cpp'),('print-header',r/'sims/firesim/sim/goldengate-circt/lib/Support/FPGAManagedPrintHeader.cpp'),('print-probe',w/'print-header-probe.cpp')]:
 obj=w/(label+'.o');cmd=[str(source) if x==str(w/'production-probe.cpp') else x.replace(str(w/'production.o'),str(obj)) for x in old['commands'][0]];commands.append(cmd)
 if obj.exists() and obj.stat().st_mtime>source.stat().st_mtime:print(label,'existing object',flush=True);continue
 with (w/(label+'-compile.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(label,p.returncode,flush=True);assert p.returncode==0
link=old['commands'][-1].copy();index=link.index(str(w/'production.o'));link[index:index+1]=[str(w/'print-header.o'),str(w/'print-probe.o')];link=[str(w/'engine.o') if x.endswith('CMakeFiles/goldengate-print-binding-test.dir/lib/Transforms/FPGAManagedStreamEngine.cpp.o') else x for x in link];link[link.index('-o')+1]=str(w/'print-header-probe');commands.append(link)
with (w/'print-link.log').open('w') as log:p=subprocess.run(link,cwd=b,stdout=log,stderr=subprocess.STDOUT)
print('print link',p.returncode,flush=True);assert p.returncode==0
(w/'print-build.json').write_text(json.dumps(dict(commands=commands,binary_sha256=hashlib.sha256((w/'print-header-probe').read_bytes()).hexdigest(),source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [r/'sims/firesim/sim/goldengate-circt/lib/Support/FPGAManagedPrintHeader.cpp',r/'sims/firesim/sim/goldengate-circt/include/goldengate/FPGAManagedPrintHeader.h',r/'sims/firesim/sim/goldengate-circt/lib/Transforms/FPGAManagedStreamEngine.cpp',r/'sims/firesim/sim/goldengate-circt/include/goldengate/FIRRTLModuleEquivalence.h',w/'print-header-probe.cpp']}),indent=2)+'\n')

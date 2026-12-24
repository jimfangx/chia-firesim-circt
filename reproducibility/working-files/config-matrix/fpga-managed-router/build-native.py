from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-router';b=r/'.local/goldengate-circt-tests';old=json.loads((r/'.local/config-matrix/fpga-managed-control/native-build.json').read_text());template=old['commands'][1];old_dir=r/'.local/config-matrix/fpga-managed-control';commands=[];sources=[];objects=[]
for name,source in [('router',r/'sims/firesim/sim/goldengate-circt/lib/Transforms/FPGAManagedControlRouter.cpp'),('probe',w/'router-probe.cpp')]:
 obj=w/(name+'.o');objects.append(str(obj));sources.append(source);cmd=[str(source) if x==str(old_dir/'control-probe.cpp') else x.replace(str(old_dir/'probe.o'),str(obj)) for x in template];commands.append(cmd)
 with (w/(name+'-compile.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True);assert p.returncode==0
link=old['commands'][-1];link=[x for x in link if x!=str(old_dir/'control.o')];link=[x if x!=str(old_dir/'probe.o') else str(w/'probe.o') for x in link];index=link.index(str(w/'probe.o'));link.insert(index,str(w/'router.o'));link[link.index('-o')+1]=str(w/'router-probe');commands.append(link)
with (w/'link.log').open('w') as log:p=subprocess.run(link,cwd=b,stdout=log,stderr=subprocess.STDOUT)
print('link',p.returncode,flush=True);assert p.returncode==0
sources.append(r/'sims/firesim/sim/goldengate-circt/include/goldengate/FPGAManagedControlRouter.h')
(w/'native-build.json').write_text(json.dumps(dict(commands=commands,source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},binary_sha256=hashlib.sha256((w/'router-probe').read_bytes()).hexdigest()),indent=2)+'\n')

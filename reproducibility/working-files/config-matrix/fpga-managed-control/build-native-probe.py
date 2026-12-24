from pathlib import Path
import hashlib,json,shlex,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';b=r/'.local/goldengate-circt-tests'
p=subprocess.run(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-C',str(b),'-t','commands','goldengate-print-binding-test'],capture_output=True,text=True,check=True)
lines=p.stdout.splitlines();old='CMakeFiles/goldengate-print-binding-test.dir/test/Transforms/PrintBridgeBindingTest.cpp.o'
recipe=shlex.split(next(line for line in lines if ' -c ' in line and line.endswith('/PrintBridgeBindingTest.cpp')))
commands=[];objects=[]
for name,source in [('control',r/'sims/firesim/sim/goldengate-circt/lib/Transforms/FPGAManagedControl.cpp'),('probe',w/'control-probe.cpp')]:
 obj=str(w/(name+'.o'));objects.append(obj)
 cmd=[str(source) if x.endswith('/test/Transforms/PrintBridgeBindingTest.cpp') else obj if x==old else obj+'.d' if x==old+'.d' else x for x in recipe]
 commands.append(cmd)
 if Path(obj).exists() and Path(obj).stat().st_mtime>source.stat().st_mtime:
  print(name,'existing object',flush=True);continue
 with (w/(name+'-compile.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True);assert p.returncode==0,name
link=shlex.split(lines[-1]);start=next(i for i,x in enumerate(link) if x.endswith('/c++'));link=link[start:];link=link[:link.index('&&')] if '&&' in link else link
index=link.index(old);link[index:index+1]=objects;link[link.index('-o')+1]=str(w/'control-probe');commands.append(link)
with (w/'link.log').open('w') as log:p=subprocess.run(link,cwd=b,stdout=log,stderr=subprocess.STDOUT)
print('link',p.returncode,flush=True);assert p.returncode==0
(w/'native-build.json').write_text(json.dumps(dict(commands=commands,returncode=p.returncode,binary_sha256=hashlib.sha256((w/'control-probe').read_bytes()).hexdigest(),scope='Independent control allocation verifier, linked to frozen existing Print binding implementation objects; existing production binaries remain untouched.'),indent=2)+'\n')

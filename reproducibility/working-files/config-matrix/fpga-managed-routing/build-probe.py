from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';old_dir=r/'.local/config-matrix/fpga-managed-router';b=r/'.local/goldengate-circt-tests';old=json.loads((old_dir/'native-build.json').read_text());cmd=[x.replace(str(old_dir/'router-probe.cpp'),str(w/'routing-probe.cpp')).replace(str(old_dir/'probe.o'),str(w/'probe.o')) for x in old['commands'][1]]
with (w/'probe-compile.log').open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
print('probe compile',p.returncode,flush=True);assert p.returncode==0
link=[x.replace(str(old_dir/'probe.o'),str(w/'probe.o')) if x!=str(old_dir/'router-probe') else str(w/'routing-probe') for x in old['commands'][-1]];link.insert(link.index(str(w/'probe.o')),str(w/'routing.o'));link=[str(w/'engine.o') if x.endswith('CMakeFiles/goldengate-print-binding-test.dir/lib/Transforms/FPGAManagedStreamEngine.cpp.o') else x for x in link]
with (w/'link.log').open('w') as log:p=subprocess.run(link,cwd=b,stdout=log,stderr=subprocess.STDOUT)
print('link',p.returncode,flush=True);assert p.returncode==0
(w/'native-build.json').write_text(json.dumps(dict(commands=[json.loads((w/'routing-compile.json').read_text())['command'],cmd,link],binary_sha256=hashlib.sha256((w/'routing-probe').read_bytes()).hexdigest(),source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [r/'sims/firesim/sim/goldengate-circt/lib/Transforms/FPGAManagedControlRouting.cpp',r/'sims/firesim/sim/goldengate-circt/include/goldengate/FPGAManagedControlRouting.h',w/'routing-probe.cpp']}),indent=2)+'\n')

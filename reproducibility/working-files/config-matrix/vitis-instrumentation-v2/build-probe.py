from pathlib import Path
import json,hashlib,subprocess,shlex,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert build['returncode']==0 and build['unchanged_during_build']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
old=json.loads((r/'.local/config-matrix/fpga-managed-driver/probe-build.json').read_text());cmd=[x.replace(str(r/'.local/config-matrix/fpga-managed-driver/probe.o'),str(w/'publication-probe.o')).replace(str(r/'.local/config-matrix/fpga-managed-driver/driver-probe.cpp'),str(w/'publication-probe.cpp')) for x in old['commands'][0]]
commands=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=b,text=True).splitlines();line=[s for s in commands if ' -o goldengate-circt ' in s and 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' in s];assert len(line)==1;tokens=shlex.split(line[0]);link=tokens[tokens.index('/usr/bin/c++'):];link=link[:link.index('&&')] if '&&' in link else link;link[link.index('CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o')]=str(w/'publication-probe.o');link[link.index('-o')+1]=str(w/'publication-probe');link=[x for x in link if not x.startswith('-Wl,--dependency-file=')]
for name,command in [('compile',cmd),('link',link)]:
 with (w/('probe-'+name+'.log')).open('w') as log:p=subprocess.run(command,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True)
 if p.returncode:print((w/('probe-'+name+'.log')).read_text()[-4500:],flush=True)
 assert not p.returncode
objects={str(Path(x) if Path(x).is_absolute() else b/x):sha(Path(x) if Path(x).is_absolute() else b/x) for x in link if x.endswith('.o')};proof={'commands':[cmd,link],'binary_sha256':sha(w/'publication-probe'),'object_sha256':objects,'source_sha256':{str(w/'publication-probe.cpp'):sha(w/'publication-probe.cpp')},'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'probe-build.json').write_text(json.dumps(proof,indent=2)+'\n')
input=r/'.local/config-matrix/vitis-instrumentation/assertions-debug/post-fame-vitis-platform.mlir';cmd=[str(w/'publication-probe'),str(input),str(w/'assertion-publication.json')];h=sha(cmd[0]);proof={'command':cmd,'binary_sha256':h,'input_sha256':sha(input)}
with (w/'publication-probe.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof.update(returncode=p.returncode,binary_preserved=sha(cmd[0])==h,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'publication-probe-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Native instrumentation publication probe',p.returncode,flush=True)
if p.returncode:print((w/'publication-probe.log').read_text()[-4500:],flush=True)
assert not p.returncode

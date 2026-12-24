from pathlib import Path
import hashlib,json,datetime,subprocess,shutil,shlex
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';b=r/'.local/goldengate-circt-tests';source=r/'sims/firesim/sim/goldengate-circt'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build'] and build['protected_preserved']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
names=['vitis-shim','f1-shim','fpga-top-shell','metasim-interface-header']
rows={}
for name in names:
 binary=b/('goldengate-'+name+'-test');digest=sha(binary);cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'--no-tests=error','-R','^goldengate-'+name+'$','--output-on-failure']
 with (w/(name+'-ctest.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 shutil.copy2(b/'Testing/Temporary/LastTest.log',w/(name+'-LastTest.log'))
 rows[name]={'command':cmd,'returncode':p.returncode,'binary_sha256':digest,'binary_preserved':sha(binary)==digest}
 (w/'ctest-status.json').write_text(json.dumps({'passed':all(x['returncode']==0 and x['binary_preserved'] for x in rows.values()),'completed':len(rows),'expected':len(names),'results':rows},indent=2)+'\n')
 print('CTest',name,p.returncode,flush=True)
 if p.returncode:print((w/(name+'-ctest.log')).read_text(),flush=True)
 assert not p.returncode and sha(binary)==digest
lines=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=b,text=True).splitlines()
line=[l for l in lines if ' -o goldengate-circt ' in l and 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' in l];assert len(line)==1
tokens=shlex.split(line[0]);cmd=tokens[tokens.index('/usr/bin/c++'):];cmd=cmd[:cmd.index('&&')] if '&&' in cmd else cmd
entry='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';cmd[cmd.index(entry)]='CMakeFiles/goldengate-vitis-shim-test.dir/test/Transforms/VitisShimTest.cpp.o';cmd[cmd.index('-o')+1]=str(w/'official-shim-probe');cmd=[x for x in cmd if not x.startswith('-Wl,--dependency-file=')]
objects={str(Path(x) if Path(x).is_absolute() else b/x):sha(Path(x) if Path(x).is_absolute() else b/x) for x in cmd if x.endswith('.o')}
with (w/'official-link.log').open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
assert not p.returncode,(w/'official-link.log').read_text()[-5000:]
command=[str(w/'official-shim-probe'),str(source/'test/Inputs/VitisShim'),str(r/'.local/config-matrix/fpga-managed-shell/official-vitis-shell.1.mlir'),str(w/'official')]
start={'link_command':cmd,'command':command,'binary_sha256':sha(command[0]),'object_sha256':objects,'input_sha256':{command[2]:sha(command[2])},'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(w/'official-start.json').write_text(json.dumps(start,indent=2)+'\n')
with (w/'official-run.log').open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
proof={**start,'returncode':p.returncode,'binary_preserved':sha(command[0])==start['binary_sha256'],'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(w/'official-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Actual Main-object replay',p.returncode,flush=True)
print((w/'official-run.log').read_text()[-5000:],flush=True);assert not p.returncode and proof['binary_preserved']

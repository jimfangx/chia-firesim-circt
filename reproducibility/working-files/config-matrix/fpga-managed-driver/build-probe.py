from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';b=r/'.local/goldengate-circt-tests';old=json.loads((r/'.local/config-matrix/vitis-shim/official-start.json').read_text());template=json.loads((r/'.local/config-matrix/fpga-managed-shell/official-runs.json').read_text())['shell']['commands'][0]
compile=[a.replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-probe.cpp'),str(w/'driver-probe.cpp')).replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-official.o'),str(w/'probe.o')) for a in template];link=old['link_command'];entry='CMakeFiles/goldengate-vitis-shim-test.dir/test/Transforms/VitisShimTest.cpp.o';link[link.index(entry)]=str(w/'probe.o');link.append(str(w/'FPGAManagedDriverHeader.o'));link[link.index('-o')+1]=str(w/'driver-probe')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for stage,cmd in zip(['compile','link'],[compile,link]):
 with (w/('probe-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode:print((w/('probe-'+stage+'.log')).read_text()[:5500],flush=True)
 assert not p.returncode
proof={'commands':[compile,link],'binary_sha256':sha(w/'driver-probe'),'source_sha256':{str(p):sha(p) for p in [w/'driver-probe.cpp',r/'sims/firesim/sim/goldengate-circt/lib/Support/FPGAManagedDriverHeader.cpp']},'object_sha256':{str(Path(a) if Path(a).is_absolute() else b/a):sha(Path(a) if Path(a).is_absolute() else b/a) for a in link if a.endswith('.o')}};(w/'probe-build.json').write_text(json.dumps(proof,indent=2)+'\n')
runs={}
for name,source,bits in [('control25',r/'.local/config-matrix/fpga-managed-memory/production-official.mlir',25),('vitis',r/'.local/config-matrix/fpga-managed-shell/official-vitis-memory.mlir',12)]:
 cmd=[str(w/'driver-probe'),str(source),str(w/('manual-'+name)),str(bits)];(w/(name+'-start.json')).write_text(json.dumps({'command':cmd,'binary_sha256':sha(cmd[0]),'input_sha256':sha(source),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
 with (w/(name+'-run.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True);print((w/(name+'-run.log')).read_text()[-5500:],flush=True)
 runs[name]={'command':cmd,'returncode':p.returncode,'binary_preserved':sha(cmd[0])==proof['binary_sha256'],'input_sha256':sha(source),'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'manual-runs.json').write_text(json.dumps(runs,indent=2)+'\n');assert not p.returncode and runs[name]['binary_preserved']

from pathlib import Path
import json,subprocess,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
template=json.loads((r/'.local/config-matrix/fpga-managed-shell/official-runs.json').read_text())['shell']['commands'][0]
compile=[x.replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-probe.cpp'),str(w/'emit-probe.cpp')).replace(str(r/'.local/config-matrix/fpga-managed-shell/shell-official.o'),str(w/'emit-probe.o')) for x in template]
link=json.loads((w/'official-start.json').read_text())['link_command'];old='CMakeFiles/goldengate-vitis-shim-test.dir/test/Transforms/VitisShimTest.cpp.o';link[link.index(old)]=str(w/'emit-probe.o');link[link.index('-o')+1]=str(w/'emit-probe')
for stage,cmd in zip(['compile','link'],[compile,link]):
 with (w/('emit-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print('emitter',stage,p.returncode,flush=True)
 if p.returncode:print((w/('emit-'+stage+'.log')).read_text()[-5000:],flush=True)
 assert not p.returncode
command=[str(w/'emit-probe'),str(w/'official/production.mlir'),str(w/'official/production.sv')]
proof={'command':command,'commands':[compile,link],'binary_sha256':sha(command[0]),'source_sha256':sha(w/'emit-probe.cpp'),'input_sha256':sha(command[1]),'object_sha256':{str(Path(x) if Path(x).is_absolute() else b/x):sha(Path(x) if Path(x).is_absolute() else b/x) for x in link if x.endswith('.o')},'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'emit-start.json').write_text(json.dumps(proof,indent=2)+'\n')
with (w/'emit-run.log').open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
proof.update(returncode=p.returncode,binary_preserved=sha(command[0])==proof['binary_sha256'],input_preserved=sha(command[1])==proof['input_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
if not p.returncode:proof.update(output_sha256=sha(command[2]),output_bytes=Path(command[2]).stat().st_size)
(w/'emit-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Actual simulator emitter',p.returncode,flush=True);print((w/'emit-run.log').read_text()[-5000:],flush=True)
assert not p.returncode and proof['input_preserved'] and proof['binary_preserved']

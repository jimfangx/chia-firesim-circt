from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build']
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
old=read(w/'production-official-build.json')['commands']
cmds=[[a.replace(str(w/'memory-probe.cpp'),str(w/'check-headers.cpp')).replace(str(w/'production.o'),str(w/'checks.o')).replace(str(w/'memory-probe-official'),str(w/'check-headers')) for a in cmd] for cmd in old]
for stage,cmd in zip(['compile','link'],cmds):
 with (w/('checks-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print('collateral',stage,p.returncode,flush=True)
 assert p.returncode==0,(w/('checks-'+stage+'.log')).read_text()[-3000:]
binary=sha(w/'check-headers');cmd=[str(w/'check-headers'),str(w/'production-official.mlir'),str(w/'streams'),str(w/'legacy-reference/post-fame-host-memory-platform.mlir')];inputs={str(p):sha(p) for p in map(Path,[cmd[1],cmd[3]])}
(w/'checks-run-start.json').write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=inputs),indent=2)+'\n')
with (w/'checks-run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print((w/'checks-run.log').read_text()[-4000:],flush=True);assert p.returncode==0
pairs=[(w/'streams.trace.const.h',r/'.local/config-matrix/fpga-managed-complete-banks/drivers.trace.const.h'),(w/'streams.print.const.h',r/'.local/config-matrix/fpga-managed-complete-banks/drivers.print.const.h'),(w/'streams.decoders.h',r/'.local/config-matrix/fpga-managed-complete-banks/drivers.decoders.h')]
for a,other in pairs:assert a.read_bytes()==other.read_bytes(),a
proof=dict(passed=True,scope='Actual CMake Main objects validate complete bank, functional engine and pure host-memory helper definitions against the frozen legacy producer. Print/TracerV driver fragments remain byte-identical after real memory assembly, with complete nested control routing and unchanged input IR.',commands=cmds+[cmd],binary_sha256=binary,binary_preserved=sha(w/'check-headers')==binary,input_sha256=inputs,source_sha256=sha(w/'check-headers.cpp'),object_sha256={str(Path(a) if Path(a).is_absolute() else b/a):sha(Path(a) if Path(a).is_absolute() else b/a) for a in cmds[1] if a.endswith('.o')},byte_identical_products={str(a):sha(a) for a,_ in pairs},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'stream-collateral-verification.json').write_text(json.dumps(proof,indent=2)+'\n')

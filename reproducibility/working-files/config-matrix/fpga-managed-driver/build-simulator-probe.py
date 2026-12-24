from pathlib import Path
import json,hashlib,subprocess,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';b=r/'.local/goldengate-circt-tests';build=json.loads((w/'probe-build.json').read_text());compile=[a.replace(str(w/'driver-probe.cpp'),str(w/'simulator-probe.cpp')).replace(str(w/'probe.o'),str(w/'simulator-probe.o')) for a in build['commands'][0]];link=[a.replace(str(w/'probe.o'),str(w/'simulator-probe.o')).replace(str(w/'driver-probe'),str(w/'simulator-probe')) for a in build['commands'][1]];link.append(str(w/'VitisSimulator.o'))
for stage,cmd in zip(['compile','link'],[compile,link]):
 with (w/('simulator-probe-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print('simulator probe',stage,p.returncode,flush=True)
 if p.returncode:print((w/('simulator-probe-'+stage+'.log')).read_text()[-4500:])
 assert not p.returncode
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cmd=[str(w/'simulator-probe'),str(r/'.local/config-matrix/fpga-managed-control/source-reference/post-fame-first-pipe-active-wrapper.mlir'),str(w/'manual-composed-vitis.mlir')]
proof={'commands':[compile,link],'command':cmd,'binary_sha256':sha(cmd[0]),'input_sha256':sha(cmd[1]),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'simulator-probe-start.json').write_text(json.dumps(proof,indent=2)+'\n')
with (w/'simulator-probe-run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof.update(returncode=p.returncode,binary_preserved=sha(cmd[0])==proof['binary_sha256'],input_preserved=sha(cmd[1])==proof['input_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'simulator-probe-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('simulator replay',p.returncode,flush=True);print((w/'simulator-probe-run.log').read_text()[-4500:],flush=True);assert not p.returncode

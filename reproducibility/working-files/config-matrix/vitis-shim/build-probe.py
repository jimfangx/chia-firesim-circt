from pathlib import Path
import json,subprocess,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';b=r/'.local/goldengate-circt-tests';cmds=json.loads((w/'probe-commands.json').read_text())
for stage,cmd in zip(['compile','link'],cmds):
 with (w/('probe-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode:print((w/('probe-'+stage+'.log')).read_text()[:6000],flush=True)
 assert not p.returncode
cmd=[str(w/'shim-probe'),str(w),str(r/'.local/config-matrix/fpga-managed-shell/official-vitis-shell.1.mlir'),str(w/'manual')]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
(w/'probe-start.json').write_text(json.dumps({'command':cmd,'binary_sha256':sha(cmd[0]),'input_sha256':{cmd[2]:sha(cmd[2])},'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
with (w/'probe-run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print('run',p.returncode,flush=True);print((w/'probe-run.log').read_text()[-5000:],flush=True)
(w/'probe-terminal.json').write_text(json.dumps({'returncode':p.returncode,'binary_preserved':sha(cmd[0])==json.loads((w/'probe-start.json').read_text())['binary_sha256'],'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
assert not p.returncode

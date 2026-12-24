from pathlib import Path
import hashlib,json,subprocess,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[]
for p in (r/'.local/config-matrix/vitis-instrumentation-matrix-20261120/rows').glob('*/result.json'):
 j=json.loads(p.read_text())
 if j['status']=='compiled' and j['target']=='chipyard.AES256ECBRocketConfig' and not j['settings']['memory']:rows.append(j)
assert len(rows)==1;row=rows[0];cmd=row['command'].copy();directory=w/'assertions-debug';cmd[cmd.index('--output-dir')+1]=str(directory);cmd+=['--emit-debug-snapshots','--debug-snapshot-filter=post-fame-vitis-platform'];image=sha(cmd[0]);assert image==row['compiler_sha256']
with (w/'assertions-debug.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof={'command':cmd,'returncode':p.returncode,'compiler_sha256':image,'compiler_preserved':sha(cmd[0])==image,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'assertions-debug-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Assertion production graph snapshot',p.returncode,flush=True)
if p.returncode:print((w/'assertions-debug.log').read_text()[-3000:])
assert not p.returncode

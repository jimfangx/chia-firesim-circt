from pathlib import Path
import hashlib,json,subprocess,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-groundtest';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[]
for p in (r/'.local/config-matrix/vitis-groundtest-matrix-20261120/rows').glob('*/result.json'):
 j=json.loads(p.read_text())
 if j['status']=='compiled' and j['target']=='chipyard.BoomV3TraceGenConfig' and not j['settings']['asserts'] and not j['settings']['counter'] and not j['settings']['memory']:rows.append(j)
assert len(rows)==1;row=rows[0];cmd=row['command'].copy();directory=w/'groundtest-debug';cmd[cmd.index('--output-dir')+1]=str(directory);cmd+=['--emit-debug-snapshots','--debug-snapshot-filter=post-fame-vitis-platform'];image=sha(cmd[0]);assert image==row['compiler_sha256']
with (w/'groundtest-debug.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof={'command':cmd,'returncode':p.returncode,'compiler_sha256':image,'compiler_preserved':sha(cmd[0])==image,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'groundtest-debug-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('GroundTest production graph snapshot',p.returncode,flush=True)
if p.returncode:print((w/'groundtest-debug.log').read_text()[-3000:])
assert not p.returncode

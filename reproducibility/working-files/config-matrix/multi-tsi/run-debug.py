from pathlib import Path
import json,os,sys
sys.path.insert(0,'automation/config_matrix');import matrix
w=Path('.local/config-matrix/multi-tsi').resolve();rows=[]
for job in json.loads((w/'debug-jobs.json').read_text()):
 d=job['data'];out=w/'selected-debug'/job['name'];cmd=list(d['command']);cmd[cmd.index('--output-dir')+1]=str(out/'candidate');cmd+=['--debug-snapshot-filter=tsi','--debug-snapshot-filter=control-address-decode']
 r=matrix.execute(cmd,out,7200,dict(os.environ));r.update(name=job['name'],source_receipt=job['receipt'],source_receipt_sha256=matrix.digest(Path(job['receipt'])),compiler_sha256=d['compiler_sha256'])
 if r['returncode']==0:r['products'],err=matrix.complete_files(out/'candidate',d['platform']);assert not err,err
 r['debug_snapshots']={p.name:matrix.digest(p) for p in (out/'candidate').glob('post-*.mlir')};assert r['debug_snapshots'];assert all('tsi' in n or 'control-address-decode' in n for n in r['debug_snapshots'])
 assert r['returncode']==d['returncode'],r['stderr_tail'];matrix.write_json(out/'result.json',r);rows.append(r);print(job['name'],r['returncode'],len(r['debug_snapshots']),flush=True)
matrix.write_json(w/'selected-debug-results.json',rows)

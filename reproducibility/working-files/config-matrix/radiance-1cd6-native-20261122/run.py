from pathlib import Path
import json,subprocess,collections
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;p=out/'launch.json';j=json.loads(p.read_text());j['status']='running';p.write_text(json.dumps(j,indent=2)+'\n')
with (out/'run.log').open('w') as log:r=subprocess.run(j['command'],cwd=root,stdout=log,stderr=subprocess.STDOUT)
rows=[json.loads(f.read_text()) for f in out.glob('rows/*/result.json')];counts=dict(collections.Counter(x['status'] for x in rows));passed=r.returncode==0 and len(rows)==1 and counts=={'compiled':1};j.update(status='compiled_pending_full_audit' if passed else 'failed_actual_row_status',framework_returncode=r.returncode,row_counts=counts);p.write_text(json.dumps(j,indent=2)+'\n');print('Latest original Radiance1cd6 actual row statuses',counts,flush=True);raise SystemExit(0 if passed else 1)

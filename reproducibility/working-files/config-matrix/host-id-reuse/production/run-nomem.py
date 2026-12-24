from pathlib import Path
import json,subprocess
w=Path(__file__).resolve().parent;d=json.loads((w/'nomem-launch.json').read_text());
with(w/'nomem-baseline.log').open('w')as log:r=subprocess.run(d['command'],stdout=log,stderr=subprocess.STDOUT)
d['returncode']=r.returncode;(w/'nomem-baseline-terminal.json').write_text(json.dumps(d,indent=2)+'\n');print('Fresh no-memory baseline',r.returncode,flush=True)

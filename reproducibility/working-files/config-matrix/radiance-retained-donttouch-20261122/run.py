from pathlib import Path
import json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;p=out/'launch.json';j=json.loads(p.read_text());j['status']='running';p.write_text(json.dumps(j,indent=2)+'\n')
with (out/'run.log').open('w') as log:r=subprocess.run(j['command'],cwd=root,stdout=log,stderr=subprocess.STDOUT)
j.update(status='native_invocation_finished',returncode=r.returncode);p.write_text(json.dumps(j,indent=2)+'\n');print('Latest Radiance retained-DontTouch native invocation',r.returncode,flush=True)

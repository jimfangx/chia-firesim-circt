from pathlib import Path
from datetime import datetime,timezone
import fcntl,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json';manifest=json.loads(inventory.read_text());verify_sources(manifest)
plan=json.loads((out/'launch.json').read_text());targets=plan['targets'];frontend=Path(manifest['frontend']);assert matrix.digest(frontend)==manifest['frontend_sha256']
pins={str(p):matrix.digest(p) for p in [Path(__file__),inventory,frontend,out/'launch.json']}
record={'input_sha256':pins,'frontend_sha256':manifest['frontend_sha256'],'elaborations':[],'all_invocations_finished':False,'scope':'Original TestHarness reference elaborations with the exact same original target config recipes as new FireSim runs. Original external source generators and all files retained. Complete ChipTop fidelity comparisons are required separately; source failures remain visible.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'reference-results.json',record)
save()
env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
for target in targets:
 config=next(t for t in manifest['targets'] if t['name']==target);destination=out/('reference-'+target.rsplit('.',1)[-1]);destination.mkdir(exist_ok=False)
 cmd=[manifest['java'],'-Xmx8G','-cp',manifest['frontend'],'chipyard.Generator','--target-dir',str(destination),'--name','FireSim','--top-module','chipyard.harness.TestHarness','--configs',','.join(config['configs'])]
 entry={'target':target,'configs':config['configs'],'command':cmd,'output':str(destination),'started_utc':datetime.now(timezone.utc).isoformat()}
 with (root/'.local/config-matrix/frontend.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);print('Original path-source target reference starting',target,flush=True)
  with (destination/'stdout.log').open('w') as stdout,(destination/'stderr.log').open('w') as stderr:r=subprocess.run(cmd,cwd=root,env=env,stdout=stdout,stderr=stderr)
  entry['returncode']=r.returncode
  if not r.returncode:
   extra,resources=matrix.snapshot_blackboxes(destination);entry['resources']=resources;entry['products']={n:matrix.digest(destination/n) for n in ['FireSim.fir','FireSim.anno.json']};entry['products'].update(extra)
 record['elaborations'].append(entry);save();print('Original path-source reference terminal',target,r.returncode,flush=True)
record['all_invocations_finished']=True;save()

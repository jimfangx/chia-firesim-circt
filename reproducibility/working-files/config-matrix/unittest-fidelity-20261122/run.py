from pathlib import Path
from datetime import datetime,timezone
import fcntl,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
inventory=root/'.local/config-matrix/unittest-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text());verify_sources(manifest)
inputs={str(p):matrix.digest(p) for p in [inventory,Path(manifest['frontend']),Path(__file__)]}
record={'input_sha256':inputs,'frontend_sha256':manifest['frontend_sha256'],'elaborations':[],'all_invocations_finished':False,'scope':'Every discovered no-argument original unit-test Config declaration on original TestHarness and FireSim wrapper. Original source tests/durations/checks retained. Original parameter-incomplete selectors remain visible failures rather than globally excluded; parameterized fragment choices remain pending. Native compilation and whole target fidelity are separate checks.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in inputs.items());matrix.write_json(out/'elaboration-results.json',record)
save()
env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
targets=sorted(manifest['targets'],key=lambda t:(t['source_role']!='named_test_configuration',t['name']))
for target in targets:
 for label,top in [('original','chipyard.unittest.TestHarness'),('firesim',target['standalone_top_module'])]:
  name=target['name'].rsplit('.',1)[-1]+'-'+label;destination=out/name;destination.mkdir(exist_ok=False)
  cmd=[manifest['java'],'-Xmx8G','-cp',manifest['frontend'],'chipyard.Generator','--target-dir',str(destination),'--name','FireSim','--top-module',top,'--configs',','.join(target['configs'])]
  entry={'name':name,'target':target['name'],'configs':target['configs'],'top':top,'command':cmd,'output':str(destination),'started_utc':datetime.now(timezone.utc).isoformat()}
  with (root/'.local/config-matrix/frontend.lock').open('w') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);print('Original unit-test composition starting',name,flush=True)
   with (destination/'stdout.log').open('w') as stdout,(destination/'stderr.log').open('w') as stderr:r=subprocess.run(cmd,cwd=root,env=env,stdout=stdout,stderr=subprocess.STDOUT)
   entry['returncode']=r.returncode
   if r.returncode==0:
    extra,resources=matrix.snapshot_blackboxes(destination);entry['resources']=resources;entry['products']={n:matrix.digest(destination/n) for n in ['FireSim.fir','FireSim.anno.json']};entry['products'].update(extra)
  entry['stderr_tail']=(destination/'stderr.log').read_text()[-5000:]
  record['elaborations'].append(entry);save();print('Original unit-test composition terminal',name,r.returncode,flush=True)
record['all_invocations_finished']=True;save()

from pathlib import Path
import fcntl,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
from hardware_fidelity import compare
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json';manifest=json.loads(inventory.read_text());verify_sources(manifest)
target=next(t for t in manifest['targets'] if t['name']=='chipyard.Cloned64MegaBoomV4Config')
pins={str(p):matrix.digest(p) for p in [Path(__file__),inventory,Path(manifest['frontend'])]}
record={'input_sha256':pins,'frontend_sha256':manifest['frontend_sha256'],'target':target['name'],'configs':target['configs'],'elaborations':[],'all_invocations_finished':False,'scope':'Exact original64-clone MegaBOOM V4 target using the current prototype-preserving frontend. Original source target and FireSim pair, with original64cores, traces, memory and logical clock relationships retained. Prior7200s native timeouts are not ineligibility; source fidelity and new compiler results remain separate.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'elaboration-results.json',record)
save();env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
for name,top in [('original','chipyard.harness.TestHarness'),('firesim','firechip.chip.FireSim')]:
 dest=out/name;dest.mkdir(exist_ok=False)
 cmd=[manifest['java'],'-Xmx12G','-cp',manifest['frontend'],'chipyard.Generator','--target-dir',str(dest),'--name','FireSim','--top-module',top,'--configs',','.join(target['configs'])]
 entry={'name':name,'target':target['name'],'configs':target['configs'],'top':top,'command':cmd,'output':str(dest)}
 with (root/'.local/config-matrix/frontend.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);print('Original64-clone V4 source starting',name,flush=True)
  with (dest/'stdout.log').open('w') as stdout,(dest/'stderr.log').open('w') as stderr:r=subprocess.run(cmd,cwd=root,env=env,stdout=stdout,stderr=subprocess.STDOUT)
  entry['returncode']=r.returncode
  if not r.returncode:
   extra,resources=matrix.snapshot_blackboxes(dest);entry.update(resources=resources,products={n:matrix.digest(dest/n) for n in ['FireSim.fir','FireSim.anno.json']});entry['products'].update(extra)
 record['elaborations'].append(entry);save();print('Original64-clone V4 source terminal',name,r.returncode,flush=True)
 if r.returncode:raise SystemExit(r.returncode)
proof=compare(out/'original/FireSim.fir',out/'firesim/FireSim.fir','ChipTop');matrix.write_json(out/'target-fidelity.json',proof);assert proof['status']=='passed',proof['changed_definitions']
record['all_invocations_finished']=True;save();print('Original64clone V4 source fidelity',proof['identical_reachable_definitions'],flush=True)

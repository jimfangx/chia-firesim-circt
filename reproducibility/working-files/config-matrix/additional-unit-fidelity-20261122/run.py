from pathlib import Path
from datetime import datetime,timezone
import fcntl,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
inventory=root/'.local/config-matrix/additional-unit-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text());verify_sources(manifest)
inputs={str(p):matrix.digest(p) for p in [inventory,Path(manifest['frontend']),Path(__file__)]}
record={'input_sha256':inputs,'frontend_sha256':manifest['frontend_sha256'],'elaborations':[],'all_invocations_finished':False,'scope':'Every discovered additional TestChip/Radiance no-argument unit-test Config declaration on original TestHarness and FireSim wrapper. Original source tests/durations/checks retained. Original parameter-incomplete selectors remain visible failures rather than globally excluded; parameterized fragment choices remain pending. Native compilation and whole target fidelity are separate checks.','full_matrix_complete':False}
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
  entry['stdout_tail']=(destination/'stdout.log').read_text()[-5000:] if r.returncode else ''; entry['stderr_tail']=(destination/'stderr.log').read_text()[-5000:]
  record['elaborations'].append(entry);save();print('Original unit-test composition terminal',name,r.returncode,flush=True)
record['all_invocations_finished']=True;save()
from hardware_fidelity import compare
entries={e['name']:e for e in record['elaborations']};proofs=[];unresolved=[]
for target in manifest['targets']:
 short=target['name'].rsplit('.',1)[-1]
 a,b=[entries[short+'-'+s] for s in ['original','firesim']]
 if a['returncode'] or b['returncode']:
  unresolved.append({'target':target['name'],'original_returncode':a['returncode'],'firesim_returncode':b['returncode'],'original_stdout_tail':a['stdout_tail'],'firesim_stdout_tail':b['stdout_tail'],'classification':'source_composition_or_adaptation_unresolved_not_native_pass_or_global_exclusion'})
  continue
 result=compare(Path(a['output'])/'FireSim.fir',Path(b['output'])/'FireSim.fir','TestHarness')
 proof=out/'fidelity'/(short+'.json');proof.parent.mkdir(exist_ok=True);matrix.write_json(proof,result)
 proofs.append({'target':target['name'],'status':result['status'],'identical_original_harness_definitions':result['identical_reachable_definitions'],'proof':str(proof),'proof_sha256':matrix.digest(proof),'external_modules':[n for n,d in result['original_definitions'].items() if d['external']]})
result={'status':'source_pairs_attempted','noarg_declarations':len(manifest['targets']),'actual_elaborations':len(record['elaborations']),'original_harness_fidelity':proofs,'unresolved_source_compositions':unresolved,'input_sha256':{str(p):matrix.digest(p) for p in [Path(__file__),inventory,out/'elaboration-results.json',root/'automation/config_matrix/hardware_fidelity.py']},'scope':'Original12additional TestChip/Radiance unit Config compositions on both harnesses, all24actual attempts. Preserve original hardware, source parameters, independent clocks, tracefiles, assertions and completion. Source-fidelity passes remain separate from source-class coverage, faithful clock/DPI adaptation and native/SDK support. No native/compiler support or full-matrix completion claim.','full_matrix_complete':False}
matrix.write_json(out/'source-verification.json',result);print('Additional unit source pairing terminal',len(proofs),'pairs with fidelity results;',len(unresolved),'unresolved source compositions',flush=True)

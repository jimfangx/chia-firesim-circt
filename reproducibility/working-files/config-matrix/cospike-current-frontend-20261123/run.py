from pathlib import Path
import fcntl,hashlib,json,os,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
jar=base/'tacit-canonical-frontend-reproduction-20261123/frontend.jar';assert digest(jar)=='99140b6f8082be67a3b056d85906d15b847de0c824b58c6cc32a79dae308c2ea'
old=base/'current-source-remaining-baseline-20261120/inputs/d8bd3a39207155b3be3f75e3271dd7de68a79d13fabe3959bfe29cfa84d82238';parent=load(old/'result.json');assert parent['status']=='elaborated'
source=out/'input';assert not source.exists();source.mkdir()
cmd=list(parent['command']);cmd[cmd.index('-cp')+1]=str(jar);cmd[cmd.index('--target-dir')+1]=str(source)
env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
record=dict(status='waiting_for_shared_frontend_lock',command=cmd,frontend=str(jar),frontend_sha256=digest(jar),parent=str(old/'result.json'),parent_sha256=digest(old/'result.json'),target=parent['target'],full_matrix_complete=False)
p=out/'verification.json'
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
with (base/'frontend.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX);record['status']='current_frontend_elaborating';save();start=time.monotonic()
 with (out/'generator.stdout').open('w') as stdout,(out/'generator.stderr').open('w') as stderr:r=subprocess.run(cmd,cwd=root,env=env,stdout=stdout,stderr=stderr)
 record.update(returncode=r.returncode,seconds=round(time.monotonic()-start,3));save();assert r.returncode==0
 extra,resources=matrix.snapshot_blackboxes(source)
products={n:digest(source/n) for n in ['FireSim.fir','FireSim.anno.json']};products.update(extra)
record.update(status='current_frontend_generated_fidelity_comparison_pending',products=products,resources=resources,adaptation_error=matrix.adaptation_error(source));save();assert not record['adaptation_error']
comparisons={n:dict(original=parent['products'][n],current=products[n],byte_identical=parent['products'][n]==products[n]) for n in ['FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json']}
record.update(comparisons=comparisons,status='passed_current_frontend_exact_complete_original_Cospike_inputs' if all(x['byte_identical'] for x in comparisons.values()) else 'current_frontend_complete_inputs_differ_require_fidelity_audit');save();print(record['status'],flush=True)

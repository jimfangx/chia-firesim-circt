from pathlib import Path
import json,subprocess,hashlib,shutil
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());first=out/'first1-verification.json';shutil.copy2(out/'verification.json',first);assert load(first)['status']=='passed_selected_original_reference' and len(load(first)['cases'])==1
names=['EvalTestConfig%02d'%i for i in range(1,9)];cmd=['python3','-u',str(out/'run.py'),*names]
pins={str(p):D(p) for p in [Path(__file__),out/'run.py',out/'test.cpp',first]};record={'status':'running','input_sha256':pins,'command':cmd,'full_matrix_complete':False,'scope':'All nine original standalone NoCEval full traffic/reference runs. Original target/config/source constraints, flow-pipe queues and CPP generator retained. Direct original-source reference only; no FireSim matrix pass.'}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'all9-verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
with (out/'all9.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['returncode']=r.returncode;save();assert r.returncode==0,(out/'all9.log').read_text()[-4000:]
second=load(out/'verification.json');assert second['status']=='passed_selected_original_reference' and len(second['cases'])==8
cases=load(first)['cases']+second['cases'];assert {c['target'] for c in cases}=={'EvalTestConfig%02d'%i for i in range(9)};assert all(c['status']=='passed' for c in cases)
# Actual VPI argument handling remains active; no NO_VPI simplification.
negative=[str(out/'EvalTestConfig00/obj/VEvalHarness'),'+eval_params='+str(out/'deliberately-missing-eval-params.cfg')];assert not (out/'deliberately-missing-eval-params.cfg').exists()
with (out/'missing-plusarg-file.log').open('w') as log:n=subprocess.run(negative,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert n.returncode==1 and 'Error with config string' in (out/'missing-plusarg-file.log').read_text()
record.update(status='passed_original_reference_all9',all_invocations_finished=True,verified_targets=9,cases=cases,missing_plusarg_file={'command':negative,'returncode':n.returncode,'log_sha256':D(out/'missing-plusarg-file.log')},remaining_receipt_sha256=D(out/'verification.json'));save();print('All nine original NoCEval full-network references passed',flush=True)

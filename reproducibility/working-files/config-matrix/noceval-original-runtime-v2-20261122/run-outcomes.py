from pathlib import Path
import json,subprocess,hashlib,shutil
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());failed=out/'selected01to03-terminal.json';shutil.copy2(out/'verification.json',failed);prior=load(failed);assert len(prior['cases'])==3 and prior['cases'][-1]['target']=='EvalTestConfig03' and prior['cases'][-1]['steps'][-1]['returncode']==-6
old=load(out/'all9-verification.json');old.update(status='stopped_at_original_reference_fatal',all_invocations_finished=True,remaining_targets_unattempted=5);(out/'all9-verification.json').write_text(json.dumps(old,indent=2)+'\n')
pins={str(p):D(p) for p in [Path(__file__),out/'run.py',out/'test.cpp',out/'first1-verification.json',failed]};cases=load(out/'first1-verification.json')['cases']+prior['cases'];record={'status':'running','input_sha256':pins,'cases':cases,'scope':'Collect original standalone NoCEval outcomes for all nine original configurations, preserving original traffic and all thresholds. Original fatal criteria are recorded as failures, not relaxed or counted as passes. These are source references for a future faithful FireSim adapter, not native matrix passes.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'outcomes-all9.json').write_text(json.dumps(record,indent=2)+'\n')
save()
# Confirm the original config03 performance failure is reproducible without
# any frontend/compiler/traffic changes or reduced thresholds.
repeat=[str(out/'EvalTestConfig03/obj/VEvalHarness')]
with (out/'config03-repeat.log').open('w') as log:r=subprocess.run(repeat,cwd=root,stdout=log,stderr=subprocess.STDOUT)
text=(out/'config03-repeat.log').read_text();assert r.returncode==-6 and 'Max latency: 239' in text and '239 > 210' in text
record['config03_repeat']={'command':repeat,'returncode':r.returncode,'log_sha256':D(out/'config03-repeat.log'),'same_original_latency_failure':True};save()
for i in range(4,9):
 name='EvalTestConfig%02d'%i;cmd=['python3','-u',str(out/'run.py'),name]
 with (out/(name+'-launch.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 receipt=out/(name+'-reference.json');shutil.copy2(out/'verification.json',receipt);d=load(receipt);assert len(d['cases'])==1 and d['cases'][0]['target']==name;case=d['cases'][0];assert len(case['steps'])==4 and all(s['returncode']==0 for s in case['steps'][:-1]),(name,case['steps']);case['supervisor_returncode']=r.returncode;case['reference_receipt_sha256']=D(receipt)
 if case['steps'][-1]['returncode']:
  case['status']='original_reference_failed';case['failure_tail']=(out/name/'original.log').read_text()[-1600:];assert r.returncode!=0
 else:assert r.returncode==0 and case['status']=='passed'
 cases.append(case);save();print('Original NoCEval outcome recorded',name,case['status'],flush=True)
assert len(cases)==9 and {c['target'] for c in cases}=={'EvalTestConfig%02d'%i for i in range(9)}
for c in cases:
 if c.get('status')!='passed':c['status']='original_reference_failed'
negative=[str(out/'EvalTestConfig00/obj/VEvalHarness'),'+eval_params='+str(out/'deliberately-missing-eval-params.cfg')];assert not (out/'deliberately-missing-eval-params.cfg').exists()
with (out/'missing-plusarg-file.log').open('w') as log:r=subprocess.run(negative,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==1 and 'Error with config string' in (out/'missing-plusarg-file.log').read_text();record['missing_plusarg_file']={'command':negative,'returncode':r.returncode,'log_sha256':D(out/'missing-plusarg-file.log')}
record.update(status='collected_original_reference_outcomes_all9',all_invocations_finished=True,reference_successes=sum(c['status']=='passed' for c in cases),reference_failures=[c['target'] for c in cases if c['status']!='passed'],all9_reference_tests_passed=all(c['status']=='passed' for c in cases));save();print('All nine original NoCEval outcomes collected',record['reference_successes'],record['reference_failures'],flush=True)

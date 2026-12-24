from pathlib import Path
import json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
source=out/'source-verification.json';proof=json.loads(source.read_text());assert proof['status']=='passed' and len(proof['complete_original_compositions'])==12
first=json.loads((out/'terminal-first.json').read_text());assert first['all_invocations_finished'] and first['native_returncode']==first['sdk_returncode']==0
inventory=root/'.local/config-matrix/unittest-inventory-20261122/inventory.json';compiler=first['compiler'];assert matrix.digest(compiler['path'])==compiler['sha256']
base=['python3',str(root/'automation/config_matrix/unittest_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for target in proof['complete_original_compositions']:base+=['--target',target]
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
inputs={str(p):matrix.digest(p) for p in [Path(__file__),source,inventory,out/'terminal-first.json']+[root/'automation/config_matrix'/n for n in ['unittest_matrix.py','matrix.py','extended_matrix.py','control_matrix.py','verify_sdk.py']]}
record={'compiler':compiler,'input_sha256':inputs,'phases':[],'planned_unique_cells':192,'all_invocations_finished':False,'scope':'All12 source-complete original UnitTest configurations on ten platforms, plus both assertion and printf modes on F2/Vitis.120baseline cells plus72additional feature cells; existing12firstphase baseline cells reused.4source-parameter-incomplete selectors remain explicit unresolved compositions. SDK audits include the union of completed phases, so its single-selection flag may be false when extra earlier rows exist; exact union verification is separate. Full target/options crossbar incomplete.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in inputs.items());matrix.write_json(out/'launch-all.json',record)
save()
for name,extra in [('all-platforms',[]),('asserts-prints',['--platform','f2','--platform','vitis','--axis','asserts=','--axis','asserts=WithSynthAsserts','--axis','prints=','--axis','prints=WithPrintfSynthesis'])]:
 cmd=base+extra;print('Original UnitTest source-preserving matrix starting',name,flush=True)
 with (out/('run-'+name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'summary.json').exists():shutil.copy2(out/'summary.json',out/('summary-'+name+'.json'))
 with (out/('sdk-'+name+'.log')).open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'sdk/verification.json').exists():shutil.copy2(out/'sdk/verification.json',out/('sdk-'+name+'.json'))
 record['phases'].append({'name':name,'command':cmd,'native_returncode':r.returncode,'sdk_command':sdk,'sdk_returncode':s.returncode});save();print('Original UnitTest matrix terminal',name,r.returncode,s.returncode,flush=True)
 if r.returncode or s.returncode:raise SystemExit(r.returncode or s.returncode)
record['all_invocations_finished']=True;save()

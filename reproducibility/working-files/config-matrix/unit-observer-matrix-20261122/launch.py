from pathlib import Path
import json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
inventory=root/'.local/config-matrix/unit-observer-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text());assert len(manifest['targets'])==15
compilerfile=root/'.local/config-matrix/fame-phase-verification-20261122/compiler.json';compiler=json.loads(compilerfile.read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
phase=root/'.local/config-matrix/fame-phase-verification-20261122';assert json.loads((phase/'after-result.json').read_text())['status']=='passed' and json.loads((phase/'debug-feature-verification.json').read_text())['status']=='passed' and json.loads((phase/'ctest-result.json').read_text())['returncode']==0
base=['python3',str(root/'automation/config_matrix/unit_observer_run.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--platform','f2','--platform','vitis','--axis','counter=','--axis','counter=WithAutoCounter','--axis','counter=WithAutoCounterPrintf','--axis','asserts=','--axis','asserts=WithSynthAsserts','--axis','prints=','--axis','prints=WithPrintfSynthesis','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
files=[Path(__file__),inventory,compilerfile,phase/'after-result.json',phase/'debug-feature-verification.json',phase/'ctest-result.json']+[root/'automation/config_matrix'/n for n in ['matrix.py','unit_observer_run.py','unit_test_observers.py','unittest_matrix.py','control_matrix.py','extended_matrix.py','freeze_testchip_tables.py','hardware_fidelity.py','verify_sdk.py','verify_blackboxes.py']]
pins={str(p):matrix.digest(p) for p in files};record={'compiler':compiler,'input_sha256':pins,'phases':[],'planned_unique_cells':360,'all_invocations_finished':False,'scope':'15original source-complete unit-test recipes x3real counter modes x2assertion modes x2print modes xF2/Vitis=360unique native cells. Opt-in observers annotate actual source success and imported ordinaryPrintFOps, preserving every original module byte, workload/duration and checks; TestChip stochastic tables match original source samples. Require actual nonempty bridge activation per selected feature, not just flag selection. First24ECC thenfull360; first24reused. Parameter-incomplete selectors, clock/trace host models and VLSI purpose assessments remain pending. Full Chipyard crossbar incomplete.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'launch.json',record)
save()
for name,extra in [('first-ecc24',['--target','freechips.rocketchip.unittest.ECCUnitTestConfig']),('all-functional360',[])]:
 cmd=base+extra;print('Actual unit observer counter/assert/print matrix starting',name,flush=True)
 with (out/('native-'+name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 summary=out/('summary-'+name+'.json')
 if (out/'summary.json').exists():shutil.copyfile(out/'summary.json',summary)
 with (out/('sdk-'+name+'.log')).open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'sdk/verification.json').exists():shutil.copyfile(out/'sdk/verification.json',out/('sdk-'+name+'.json'))
 entry={'name':name,'command':cmd,'native_returncode':r.returncode,'sdk_command':sdk,'sdk_returncode':s.returncode}
 if summary.exists():entry['native_counts']=json.loads(summary.read_text())['counts']
 record['phases'].append(entry);save();print('Actual observer phase terminal',name,r.returncode,s.returncode,entry.get('native_counts'),flush=True)
 if r.returncode or s.returncode:raise SystemExit(r.returncode or s.returncode)
record['all_invocations_finished']=True;save()

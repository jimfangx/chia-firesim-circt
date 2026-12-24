from pathlib import Path
import json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
source=out/'source-verification-functional.json';proof=json.loads(source.read_text());assert proof['status']=='passed' and len(proof['complete_original_compositions'])==3
compiler_file=root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json';compiler=json.loads(compiler_file.read_text())
inventory=root/'.local/config-matrix/additional-unit-inventory-workload-20261122/inventory.json';assert matrix.digest(compiler['path'])==compiler['sha256']
base=['python3',str(root/'automation/config_matrix/unit_library_run.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
targets=sum((['--target',target] for target in proof['complete_original_compositions']),[])
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
inputs={str(p):matrix.digest(p) for p in [Path(__file__),source,inventory,compiler_file]+[root/'automation/config_matrix'/n for n in ['unit_library_run.py','freeze_testchip_tables.py','unittest_matrix.py','matrix.py','extended_matrix.py','control_matrix.py','verify_sdk.py']]}
record={'compiler':compiler,'input_sha256':inputs,'phases':[],'planned_unique_cells':30,'all_invocations_finished':False,'scope':'Three source-original Tensor/TestChip standalone unit recipes on all ten platforms,30unique baseline cells. Paired full source harness fidelity retained, including all original256TestChip workload table entries; canonical runner generates fresh FireSim copies preserving these exact original draws before source input hashing. Source incomplete selectors, independent clock/trace host models and original VLSI-purpose dummies remain explicit pending assessments, not native passes. Frozen iterative dependency compiler epoch. Whole Chipyard crossbar incomplete.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in inputs.items());matrix.write_json(out/'launch.json',record)
save()
for name,extra in [('first-source-workload',['--target','testchipip.test.TestChipUnitTestConfig','--platform','f2']),('first-f2-vitis',targets+['--platform','f2','--platform','vitis']),('all-platforms',targets)]:
 cmd=base+extra;print('Additional original UnitTest source-preserving matrix starting',name,flush=True)
 with (out/('run-'+name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'summary.json').exists():shutil.copy2(out/'summary.json',out/('summary-'+name+'.json'))
 with (out/('sdk-'+name+'.log')).open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'sdk/verification.json').exists():shutil.copy2(out/'sdk/verification.json',out/('sdk-'+name+'.json'))
 record['phases'].append({'name':name,'command':cmd,'native_returncode':r.returncode,'sdk_command':sdk,'sdk_returncode':s.returncode});save();print('Additional original UnitTest matrix terminal',name,r.returncode,s.returncode,flush=True)
 if r.returncode or s.returncode:raise SystemExit(r.returncode or s.returncode)
record['all_invocations_finished']=True;save()

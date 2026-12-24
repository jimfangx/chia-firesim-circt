from pathlib import Path
import json,resource,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
old=root/'.local/config-matrix/unittest-platforms-20261122'
compiler_file=root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json';compiler=json.loads(compiler_file.read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
failures=[]
for p in old.glob('rows/*/result.json'):
 r=json.loads(p.read_text())
 if r['status']=='compile_failed':
  assert r['returncode']==-11 and r['settings']['asserts']=='WithSynthAsserts'
  failures.append((p,r))
assert len(failures)==12
out.joinpath('inputs').symlink_to(old/'inputs',target_is_directory=True)
inventory=root/'.local/config-matrix/unittest-inventory-20261122/inventory.json'
inputs={str(p):matrix.digest(p) for p in [Path(__file__),compiler_file,inventory,old/'source-verification.json']+[p for p,r in failures]+[root/'automation/config_matrix'/n for n in ['unittest_matrix.py','matrix.py','extended_matrix.py','control_matrix.py','verify_sdk.py','verify_blackboxes.py']]}
soft,hard=resource.getrlimit(resource.RLIMIT_STACK);resource.setrlimit(resource.RLIMIT_STACK,(8*1024*1024,hard));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
base=['python3',str(root/'automation/config_matrix/unittest_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
targets=sorted({r['target'] for p,r in failures})
plans=[('first-amba',['--target','freechips.rocketchip.unittest.AMBAUnitTestConfig','--platform','f2','--axis','asserts=WithSynthAsserts']),('all-original-crashes',sum((['--target',t] for t in targets),[])+['--platform','f2','--platform','vitis','--axis','asserts=WithSynthAsserts','--axis','prints=','--axis','prints=WithPrintfSynthesis'])]
record={'compiler':compiler,'stack_limit_bytes':8*1024*1024,'input_sha256':inputs,'original_failure_receipts':[str(p) for p,r in failures],'planned_unique_cells':12,'phases':[],'all_invocations_finished':False,'scope':'Fresh native+SDK compilation of all12 source-original synthesized-assertion SIGSEGV cells, on the normal8MiB stack. Original failure receipts and compiler epoch preserved; exact original immutable elaborations reused, no source assertion/test/duration edits. Original128MiB stack diagnostic is a comparator, not the support solution. Full matrix remains incomplete.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in inputs.items());matrix.write_json(out/'launch.json',record)
save()
for name,extra in plans:
 cmd=base+extra;print('Assertion recovery native starting',name,flush=True)
 with (out/('native-'+name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'summary.json').exists():shutil.copyfile(out/'summary.json',out/('summary-'+name+'.json'))
 with (out/('sdk-'+name+'.log')).open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 if (out/'sdk/verification.json').exists():shutil.copyfile(out/'sdk/verification.json',out/('sdk-'+name+'.json'))
 record['phases'].append({'name':name,'command':cmd,'native_returncode':r.returncode,'sdk_command':sdk,'sdk_returncode':s.returncode});save();print('Assertion recovery phase terminal',name,r.returncode,s.returncode,flush=True)
 if r.returncode or s.returncode:raise SystemExit(r.returncode or s.returncode)
record['all_invocations_finished']=True;save()

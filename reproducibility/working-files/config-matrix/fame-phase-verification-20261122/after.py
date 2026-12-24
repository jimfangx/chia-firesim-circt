from pathlib import Path
import json,shlex,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
before=json.loads((out/'before-result.json').read_text());compiler=json.loads((out/'compiler.json').read_text());assert before['returncode']==0 and not before['output_error'] and matrix.digest(compiler['path'])==compiler['sha256']
cmd=before['command'].copy();cmd[0]=compiler['path'];dest=out/'after';assert not dest.exists();cmd[cmd.index('--output-dir')+1]=str(dest)
pins={str(p):matrix.digest(p) for p in [Path(__file__),out/'before-result.json',out/'compiler.json',Path(compiler['path'])]};pins.update(before['input_sha256'])
print('Whole original target phase-verification timing starting',flush=True);start=time.monotonic()
with (out/'after.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
seconds=round(time.monotonic()-start,3);products,error=matrix.complete_files(dest,before['platform']) if not r.returncode else ({},'native failed')
record={'compiler':compiler,'command':cmd,'returncode':r.returncode,'seconds':seconds,'products':products,'output_error':error,'input_sha256':pins,'same_products':{},'resource_manifest_relocation':None,'sdk':[],'scope':'Same original full QuadChannelBenchmarkConfigVCU118control16IDreuse2,7. Only verifier scheduling changed from10c98. Native products and FAME selection must match exactly, except exact output-directory relocation in the resource manifest. Measured wall times are one pair under concurrent matrix load, not an isolated benchmark.','full_matrix_complete':False}
if not r.returncode and not error:
 assert set(products)==set(before['products'])
 for name,sha in products.items():
  if name=='firrtl_black_box_resource_files.f':
   old=(out/'before'/name).read_text();prefix=str(out/'before')+'/'
   lines=old.splitlines(keepends=True);assert lines and all(s.startswith(prefix) for s in lines)
   expected=''.join(str(dest)+'/'+s[len(prefix):] for s in lines);assert (dest/name).read_text()==expected
   for line in lines:
    relative=line[len(prefix):].rstrip('\n');assert matrix.digest(out/'before'/relative)==matrix.digest(dest/relative)
   record['resource_manifest_relocation']={'old_sha256':before['products'][name],'new_sha256':sha,'only_change':'Exact output directory prefix; ordered payloads and line endings preserved.'}
  else:assert sha==before['products'][name],name;record['same_products'][name]=sha
 for name in ['fame-input-selection.json','fame-output-selection.json']:
  assert (out/'before'/name).read_bytes()==(dest/name).read_bytes();record['same_products'][name]=matrix.digest(dest/name)
 source=Path(cmd[1]).parent;resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',dest);assert resource['status']=='passed',resource['errors'];record['resource_audit']=resource
 for name,directory in [('before',out/'before'),('after',dest)]:
  probe=out/(name+'-sdk.cpp');probe.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes());dep=probe.with_suffix('.d')
  sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(directory),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(probe)]
  with probe.with_suffix('.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
  entry={'name':name,'command':sdk,'returncode':s.returncode}
  if not s.returncode:
   dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);entry['input_sha256']={str(Path(p).resolve()):matrix.digest(p) for p in dependencies}
  record['sdk'].append(entry)
 assert all(e['returncode']==0 for e in record['sdk'])
 record.update(status='passed',before_seconds=before['seconds'],observed_wall_time_ratio=round(before['seconds']/seconds,3),selected_inputs=len(json.loads((dest/'fame-input-selection.json').read_text())['inputs']),selected_outputs=len(json.loads((dest/'fame-output-selection.json').read_text())['outputs']))
else:record['status']='native_failed'
assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'after-result.json',record);print('Whole-target phase-verification native/product/SDK terminal',record['status'],seconds,'previous',before['seconds'],flush=True)

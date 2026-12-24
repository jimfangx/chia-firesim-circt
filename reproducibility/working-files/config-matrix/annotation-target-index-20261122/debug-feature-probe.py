from pathlib import Path
import json,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
reference=root/'.local/config-matrix/unit-observer-v3-20261122';old=json.loads((reference/'results.json').read_text());assert old['all_invocations_finished'];base=next(c for c in old['cases'] if c['name']=='csv-printf-asserts-vitis');assert base['status']=='compiled' and base['sdk_returncode']==0
compiler=json.loads((out/'compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256'];records=[];pins={str(p):matrix.digest(p) for p in [Path(__file__),reference/'results.json',out/'compiler.json',root/'automation/config_matrix/verify_blackboxes.py',reference/'inputs/FireSim.fir',reference/'inputs/FireSim.anno.json',Path(compiler['path'])]}
for name,flags in [('normal',[]),('debug',['--emit-debug-snapshots'])]:
 dest=out/('feature-'+name);assert not dest.exists();cmd=base['command'].copy();cmd[0]=compiler['path'];cmd[cmd.index('--output-dir')+1]=str(dest);cmd+=flags
 print('Indexed lookup realCSV+Print+Assert '+name+' mode starting',flush=True)
 with (out/('feature-'+name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 products,error=matrix.complete_files(dest,'vitis') if not r.returncode else ({},'nativefailed');assert not r.returncode and not error
 same={};relocated=[]
 for f,h in products.items():
  if h==base['products'].get(f):same[f]=h;continue
  assert f=='firrtl_black_box_resource_files.f',f
  previous=reference/base['name'];prefix=str(previous)+'/'
  lines=(previous/f).read_text().splitlines(keepends=True);assert lines and all(s.startswith(prefix) for s in lines);assert (dest/f).read_text()==''.join(str(dest)+'/'+s[len(prefix):] for s in lines)
  for s in lines:
   relative=s[len(prefix):].rstrip('\n');assert matrix.digest(previous/relative)==matrix.digest(dest/relative)
  relocated.append(f)
 assert set(products)==set(base['products'])
 resource=audit(reference/'inputs/FireSim.fir',reference/'inputs/FireSim.anno.json',dest);assert resource['status']=='passed'
 if name=='debug':assert (dest/'post-fame-1-output-control.mlir').exists()
 else:assert not (dest/'post-fame-1-output-control.mlir').exists()
 probe=out/('feature-'+name+'-sdk.cpp');probe.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes())
 sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-I'+str(dest),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(probe)]
 with probe.with_suffix('.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert not s.returncode
 records.append({'name':name,'command':cmd,'returncode':r.returncode,'products':products,'byte_identical_to_pre_index_compiler_products':same,'resource_manifest_directory_relocation':relocated,'sdk_command':sdk,'sdk_returncode':s.returncode,'resource_audit':resource})
assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'debug-feature-verification.json',{'status':'passed','compiler':compiler,'cases':records,'input_sha256':pins,'scope':'Real originalECC sourceCSVcounter+Printf+SynthAsserts onVitis, same observer input. Indexed lookup compiler normal and debug modes preserve whole native products and SDK against10c98; only literal resource-manifest output directory differs. Debug retains intermediate SSA snapshots/per-channel checks. Full target source statements unchanged.','full_matrix_complete':False});print('Indexed lookup normal/debug real-feature products and SDK pass',flush=True)

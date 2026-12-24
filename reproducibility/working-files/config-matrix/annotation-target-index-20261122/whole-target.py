from pathlib import Path
import json,subprocess,time,shlex,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;base=root/'.local/config-matrix/fame-phase-verification-20261122'
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text())
previous=load(base/'after-result.json');compiler=load(out/'compiler.json');assert previous['status']=='passed' and D(compiler['path'])==compiler['sha256']
assert all(D(f)==h for f,h in previous['input_sha256'].items())
old=base/'after';dest=out/'whole-target';assert not dest.exists()
assert all(D(old/n)==h for n,h in previous['products'].items())
cmd=previous['command'].copy();cmd[0]=compiler['path'];cmd[cmd.index('--output-dir')+1]=str(dest)
pins={str(f):D(f) for f in [Path(__file__),base/'after-result.json',out/'compiler.json',Path(cmd[1]),Path(cmd[cmd.index('--annotation-file')+1])]}
print('Original QuadChannelBenchmarkConfig VCU118 control16 IDreuse2,7 starting',flush=True);start=time.monotonic()
with (out/'whole-target.log').open('w') as log:p=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
seconds=round(time.monotonic()-start,3);products,error=matrix.complete_files(dest,'vcu118') if p.returncode==0 else ({},'native failed')
r={'compiler':compiler,'target':'freechips.rocketchip.system.QuadChannelBenchmarkConfig','platform':'vcu118','command':cmd,'returncode':p.returncode,'seconds':seconds,'products':products,'output_error':error,'input_sha256':pins,'same_products':{},'sdk':[],'scope':'Exact original full QuadChannelBenchmarkConfigVCU118control16IDreuse2,7 compared with frozen82a9 compiler. Only immutable annotation lookup indexing changed. Preserve hardware, SDK, constraints, resource payloads and complete FAME selections byte for byte; resource filelist only relocates exact directory prefix. Wall time is diagnostic under concurrent load.','full_matrix_complete':False}
matrix.write_json(out/'whole-target-native-result.json',r)
assert p.returncode==0 and error is None,(p.returncode,error)
assert set(products)==set(previous['products'])
for name,h in products.items():
 if name=='firrtl_black_box_resource_files.f':
  text=(old/name).read_text();prefix=str(old)+'/';lines=text.splitlines(keepends=True);assert lines and all(x.startswith(prefix) for x in lines)
  assert (dest/name).read_text()==''.join(str(dest)+'/'+x[len(prefix):] for x in lines)
  for line in lines:assert D(old/line[len(prefix):].rstrip('\n'))==D(dest/line[len(prefix):].rstrip('\n'))
  r['resource_manifest_relocation']={'only_change':'Exact output directory prefix; ordered payloads and line endings identical','before_sha256':D(old/name),'after_sha256':h}
 else:assert h==previous['products'][name],name;r['same_products'][name]=h
for name in ['fame-input-selection.json','fame-output-selection.json']:
 assert (old/name).read_bytes()==(dest/name).read_bytes();r['same_products'][name]=D(dest/name)
source=Path(cmd[1]).parent;resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',dest);assert resource['status']=='passed',resource['errors'];r['resource_audit']=resource
probe=out/'whole-target-sdk.cpp';probe.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes());dep=probe.with_suffix('.d')
sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(dest),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(probe)]
with (out/'whole-target-sdk.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert s.returncode==0
files=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);r['sdk']=[{'command':sdk,'returncode':s.returncode,'input_sha256':{str(Path(f).resolve()):D(f) for f in files}}]
assert all(D(f)==h for f,h in pins.items());r.update(status='passed',previous_seconds=previous['seconds'],observed_wall_time_ratio=round(previous['seconds']/seconds,3),selected_inputs=len(load(dest/'fame-input-selection.json')['inputs']),selected_outputs=len(load(dest/'fame-output-selection.json')['outputs']))
matrix.write_json(out/'whole-target-result.json',r);print('Whole-target native + byte identity + SDK',r['status'],seconds,'previous',previous['seconds'],flush=True)

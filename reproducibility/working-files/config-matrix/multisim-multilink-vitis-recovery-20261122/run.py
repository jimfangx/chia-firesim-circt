from pathlib import Path
import collections,json,subprocess,time,shlex,sys,shutil
root=Path('/scratch/jfx/fsim-circt');out=root/'.local/config-matrix/multisim-multilink-vitis-recovery-20261122';out.mkdir()
shutil.copy2(Path(__file__),out/'run.py')
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text())
compiler=load(root/'.local/config-matrix/annotation-target-index-20261122/compiler.json');assert D(compiler['path'])==compiler['sha256']
p=root/'.local/config-matrix/current-frontend-crossbar-baseline-20261120/rows/6af44e01af65298ba7ba5d23260db65a38c131982df918746441204eaa8621f5/result.json';old=load(p);assert old['status']=='compile_failed';src=Path(old['input_dir']);assert all(D(src/n)==h for n,h in old['inputs'].items())
cmd=old['command'].copy();cmd[0]=compiler['path'];dest=out/'native';cmd[cmd.index('--output-dir')+1]=str(dest)
pins={str(f):D(f) for f in [out/'run.py',p,root/'.local/config-matrix/annotation-target-index-20261122/verification.json']};pins.update({str(src/n):h for n,h in old['inputs'].items()})
start=time.monotonic()
with (out/'compile.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
products,error=matrix.complete_files(dest,'vitis') if r.returncode==0 else ({},'nativefailed')
record={'target':old['target'],'platform':'vitis','compiler':compiler,'frontend_sha256':old['frontend_sha256'],'command':cmd,'returncode':r.returncode,'seconds':time.monotonic()-start,'products':products,'output_error':error,'input_sha256':pins,'source_failure_receipt':str(p),'status':'compile_failed','scope':'Exact historical two-chip MultiSimMultiLinkSymmetricChipletRocketConfig input replayed unchanged on verified indexed compiler. No child core/bridge/clock removal. Native SDK/resources/bridge retention checks required. This does not claim newly elaborated current-source target equivalence or all option/platform combinations.','full_matrix_complete':False}
matrix.write_json(out/'native-result.json',record)
if r.returncode==0 and error is None:
 count=lambda a:collections.Counter(json.dumps((v['widgetClass'],v.get('widgetConstructorKey')),sort_keys=True) for v in a if 'widgetClass' in v)
 original=load(src/'FireSim.anno.json');after=load(dest/'post-bridge-extraction-all.json');assert not(count(original)-count(after));record['original_bridge_constructors_retained']=True
 record['resource_audit']=audit(src/'FireSim.fir',src/'FireSim.anno.json',dest);assert record['resource_audit']['status']=='passed'
 probe=out/'sdk.cpp';probe.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes());dep=probe.with_suffix('.d')
 sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(dest),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(probe)]
 with (out/'sdk.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record.update(sdk_command=sdk,sdk_returncode=s.returncode);assert s.returncode==0
 deps=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);record['sdk_input_sha256']={str(Path(f).resolve()):D(f) for f in deps};record['status']='passed'
assert all(D(f)==h for f,h in pins.items());matrix.write_json(out/'verification.json',record);print('Historical multi-chip Vitis recovery',record['status'],round(record['seconds'],2),flush=True)
raise SystemExit(r.returncode or bool(error))

from pathlib import Path
import collections,hashlib,json,shlex,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
compiler=json.loads((root/'.local/config-matrix/annotation-target-index-20261122/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
validation=root/'.local/config-matrix/annotation-target-index-20261122/verification.json';assert json.loads(validation.read_text())['status']=='passed'
reference=root/'.local/config-matrix/cloned-v4-source-20261122';fidelity=reference/'target-fidelity.json';proof=json.loads(fidelity.read_text());assert proof['status']=='passed' and proof['identical_reachable_definitions']==2351
parent=json.loads((reference/'elaboration-results.json').read_text());assert parent['all_invocations_finished']
source=reference/'firesim';step=next(e for e in parent['elaborations'] if e['name']=='firesim');assert all(matrix.digest(source/n)==h for n,h in step['products'].items())
annotations=json.loads((source/'FireSim.anno.json').read_text());traces=[a for a in annotations if 'TracerV' in a.get('widgetClass','')];assert len(traces)==64 and all(a['widgetConstructorKey']['retireWidth']==4 for a in traces)
constructors=lambda rows:collections.Counter(json.dumps((r['widgetClass'],r.get('widgetConstructorKey')),sort_keys=True) for r in rows if 'widgetClass' in r)
plans=[{'name':'f2','platform':'f2','profile':'BaseF2Config','options':[]},{'name':'vitis-control13','platform':'vitis','profile':'BaseVitisConfig','options':['--control-address-bits=13']}]
pins={str(p):matrix.digest(p) for p in [Path(__file__),fidelity,reference/'elaboration-results.json',Path(compiler['path']),validation,source/'FireSim.fir',source/'FireSim.anno.json']}
record={'compiler':compiler,'frontend_sha256':parent['frontend_sha256'],'planned_cases':plans,'input_sha256':pins,'cases':[],'all_invocations_finished':False,'scope':'Exact original64-clone MegaBOOM V4,2351source definitions identical,64retireWidth4trace bridges. F2 baseline and explicit source-supported Vitis control13; no core/memory/trace shrinking, no timeout-based exclusion, no claim about default Vitis12. New indexed lookup compiler after regression and whole-target/feature identity validation. Original source/native bridge retention and SDK/resource closure checked per successful case; old live runs remain separate.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'native-results.json',record)
save()
for plan in plans:
 dest=out/('native-'+plan['name']);assert not dest.exists()
 cmd=[compiler['path'],str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(dest),'--compile-baseline','--platform-config',plan['profile'],'--nic-mode=normal','--output-filename-base','FireSim-generated']+plan['options']
 start=time.monotonic();print('Original64-clone MegaBOOM V4 native starting',plan['name'],flush=True)
 with (out/(plan['name']+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 products,error=matrix.complete_files(dest,plan['platform']) if not r.returncode else ({},'native compiler failed')
 entry=dict(plan,command=cmd,returncode=r.returncode,seconds=round(time.monotonic()-start,3),products=products,error=error,status='compiled' if not r.returncode and not error else 'compile_failed')
 if entry['status']=='compiled':
  resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',dest);assert resource['status']=='passed',resource['errors'];entry['resource_audit']=resource
  after=json.loads((dest/'post-bridge-extraction-all.json').read_text());assert not(constructors(annotations)-constructors(after));entry['original_bridge_constructors_retained']=True
  cpp=out/('sdk-'+plan['name']+'.cpp');cpp.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes());dep=cpp.with_suffix('.d')
  sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(dest),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(cpp)]
  with cpp.with_suffix('.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
  entry.update(sdk_command=sdk,sdk_returncode=s.returncode)
  if not s.returncode:
   deps=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);entry['sdk_input_sha256']={str(Path(p).resolve()):matrix.digest(p) for p in deps}
  else:entry['status']='sdk_failed'
 record['cases'].append(entry);save();print('Original64-clone V4 native terminal',plan['name'],entry['status'],flush=True)
 if entry['status']!='compiled':raise SystemExit(1)
record['all_invocations_finished']=True;save()

from pathlib import Path
import hashlib,json,os,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
shapes=load(out/'source-shapes.json');assert all(D(f)==h for f,h in shapes['input_sha256'].items())
reviewed=load(root/'.local/config-matrix/debug-rob-public-source-v2-20261122/verification.json');assert reviewed['status']=='passed'
pins={str(p):D(p) for p in [Path(__file__),out/'test.cpp',out/'prepare.py',out/'source-shapes.json',root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v',root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc']}
record={'status':'running','input_sha256':pins,'cases':[],'scope':'Exact original DPI modules, actual recorded multi-retirement instance order/counts. Separate-process original concurrent edges vs staged host callbacks with held native pop outputs, clock stalls and post-edge reset changes. Source component protocol proof only; not a native FAME/PeekPoke or whole-target adaptation proof.','full_matrix_complete':False}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
def save():
 assert all(D(f)==h for f,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
for shape in shapes['cases']:
 d=Path(shape['path']);obj=d/'obj';pins.update({str(p):D(p) for p in [d/'access.h',d/'DebugROBMultiHostTop.sv']});entry={'name':shape['name'],'targets':shape['targets'],'steps':[]};record['cases'].append(entry);save()
 cmd=[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','DebugROBMultiHostTop','--Mdir',str(obj),'-CFLAGS','-std=c++17 -O2 -I'+str(d),str(d/'DebugROBMultiHostTop.sv'),str(root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v'),str(root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc'),str(out/'test.cpp')]
 with (d/'build.log').open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 entry['steps'].append({'name':'build','command':cmd,'returncode':r.returncode});save();assert r.returncode==0
 binary=obj/'VDebugROBMultiHostTop';entry['binary_sha256']=D(binary)
 modes=[('oracle',[]),('staged',['+staged']),('wrong-post-inputs',['+staged','+post-inputs']),('wrong-early-output',['+staged','+early-output'])]
 if sum(e['kind']=='DebugROBPopTrace' for e in shape['endpoints'])>1:modes.append(('wrong-pop-order',['+staged','+reverse-pop']))
 for name,flags in modes:
  cmd=[str(binary)]+flags
  with (d/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  entry['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(d/(name+'.log'))});save();assert r.returncode==0
  if name=='oracle':entry['oracle_sha256']=D(d/'oracle.log')
  elif name=='staged':assert D(d/'staged.log')==entry['oracle_sha256'],shape['name']
  else:assert D(d/(name+'.log'))!=entry['oracle_sha256'],(shape['name'],name)
 entry['cycles']=1000;entry['output_words_per_cycle']=25*sum(e['kind']=='DebugROBPopTrace' for e in shape['endpoints']);save();print('Original multi-instance callback staging verified',shape['name'],shape['targets'],flush=True)
record.update(status='passed',all_invocations_finished=True);save()

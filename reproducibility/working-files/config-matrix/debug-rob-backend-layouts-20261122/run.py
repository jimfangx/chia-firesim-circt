from pathlib import Path
import json,subprocess,hashlib,os
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;ref=root/'automation/config_matrix/reference/debug_rob';load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();manifest=load(out/'cases.json');assert all(D(p)==h for p,h in manifest['input_sha256'].items());sdk=root/'.local/config-matrix/debug-rob-native-transport-20261122/sdk'
pins={str(p):D(p) for p in [Path(__file__),out/'cases.json',out/'test.cpp',ref/'source_debug_rob.h',ref/'debug_rob_cycle_coordinator.h',ref/'pop_output_defaults.cc',root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v',root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc']};record={'status':'running','input_sha256':pins,'cases':[],'scope':'Production generated original-source backend and callback staging for all three original target endpoint layouts, compared against already recorded separate-process original concurrent RTL source oracles with original instance identities/order. Includes Rocket nested FPU helper, WB gating, post-edge resets, high hart bit, 512-bit WB. Does not establish native multi-lane transport or whole-core equivalence.','full_matrix_complete':False};env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
def semantic(p):
 rows=[];count=0
 for line in Path(p).read_text().splitlines():
  x=line.split();row=[int(x[0]),int(x[1])];data=[int(w,16) for w in x[2:]];assert len(data)%25==0
  for i in range(0,len(data),25):
   words=data[i:i+25];valid=words[0]&1;count+=valid;row.append(tuple(words) if valid else None)
  rows.append(tuple(row))
 assert len(rows)==1000;return rows,count
for case in manifest['cases']:
 d=Path(case['path']);pins.update({str(p):D(p) for p in d.rglob('*') if p.is_file()});pins[case['oracle']]=case['oracle_sha256'];entry={'name':case['name'],'targets':case['targets'],'endpoints':case['endpoints'],'steps':[]};record['cases'].append(entry);save();obj=d/'obj'
 cmd=[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','DebugROBSourceTop','--Mdir',str(obj),'-CFLAGS','-std=c++17 -O2 -I'+str(d)+' -I'+str(d/'backend')+' -I'+str(ref)+' -I'+str(sdk),'-LDFLAGS','-Wl,--wrap=debug_rob_pop_trace',str(d/'backend/DebugROBSourceTop.sv'),str(root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v'),str(root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc'),str(ref/'pop_output_defaults.cc'),str(out/'test.cpp')]
 for name,command in [('build',cmd),('staged',[str(obj/'VDebugROBSourceTop')])]:
  with (d/(name+'.log')).open('w') as log:r=subprocess.run(command,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  entry['steps'].append({'name':name,'command':command,'returncode':r.returncode,'log_sha256':D(d/(name+'.log'))});save();assert r.returncode==0,(name,(d/(name+'.log')).read_text()[-3000:])
 expected,count=semantic(case['oracle']);actual,n=semantic(d/'staged.log');assert actual==expected and n==count>0,(case['name'],n,count);entry.update(status='passed',valid_full774bit_trace_checks=count,cycles=1000,binary_sha256=D(obj/'VDebugROBSourceTop'));save();print('Production source backend matches original layout',case['name'],count,flush=True)
record.update(status='passed',all_invocations_finished=True);save()

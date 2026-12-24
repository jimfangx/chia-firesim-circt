from pathlib import Path
import hashlib,json,os,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
shapes=load(out/'source-shapes.json');assert all(D(f)==h for f,h in shapes['input_sha256'].items())
assert any(c['targets']==['chipyard.MINV128D64RocketCosimConfig'] and len(c['endpoints'])==5 and sum(e['conditional_instance'] for e in c['endpoints'])==1 for c in shapes['cases'])
reviewed=load(root/'.local/config-matrix/debug-rob-public-source-v2-20261122/verification.json');assert reviewed['status']=='passed'
pins={str(p):D(p) for p in [Path(__file__),out/'test.cpp',out/'prepare.py',out/'source-shapes.json',root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v',root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc',root/'automation/config_matrix/reference/debug_rob/pop_output_defaults.cc']}
record={'status':'running','input_sha256':pins,'cases':[],'scope':'Original DPI modules, all nested and module-scope instances from five recorded targets; Rocket includes both conditional and unconditional FPU writebacks (five total endpoints). Conditional instance scope is recorded. Aligned independent writeback-clock gates are tested as input waveforms, not as a proof of original Core clock generation. Separate-process original concurrent edges vs staged host callbacks with held native pop outputs, clock stalls and post-edge reset changes. All lane validity bits and full774-bit payloads of valid traces compared. Original invalid payload outputs are unspecified by DPI early returns; guarded backend initializes them to zero. Source component protocol proof only; not a native FAME/PeekPoke or whole-target adaptation proof.','full_matrix_complete':False}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
def semantic(path):
 rows=[];valid_count=0
 for line in Path(path).read_text().splitlines():
  words=line.split();row=[int(words[0]),int(words[1])];payload=[int(x,16) for x in words[2:]]
  assert len(payload)%25==0
  for i in range(0,len(payload),25):
   data=payload[i:i+25];valid=data[0]&1;valid_count+=valid
   row.append(tuple(data) if valid else None)
  rows.append(tuple(row))
 assert len(rows)==1000
 return rows,valid_count

def save():
 assert all(D(f)==h for f,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
for shape in shapes['cases']:
 d=Path(shape['path']);obj=d/'obj';pins.update({str(p):D(p) for p in [d/'access.h',d/'DebugROBMultiHostTop.sv']});entry={'name':shape['name'],'targets':shape['targets'],'steps':[]};record['cases'].append(entry);save()
 cmd=[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','DebugROBMultiHostTop','--Mdir',str(obj),'-CFLAGS','-std=c++17 -O2 -I'+str(d),str(d/'DebugROBMultiHostTop.sv'),str(root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v'),str(root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc'),str(out/'test.cpp')]
 with (d/'build.log').open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 entry['steps'].append({'name':'build','command':cmd,'returncode':r.returncode});save();assert r.returncode==0
 binary=obj/'VDebugROBMultiHostTop';entry['binary_sha256']=D(binary)
 # Initialize only otherwise unspecified DPI output arguments; original queue
 # code and the original source SV remain byte-for-byte unchanged.
 guard=root/'automation/config_matrix/reference/debug_rob/pop_output_defaults.cc'
 cxx=str(root/'.conda-env/bin/x86_64-conda-linux-gnu-c++');guard_obj=d/'pop_output_defaults.o';cmd=[cxx,'-std=c++17','-O2','-c',str(guard),'-o',str(guard_obj)]
 with (d/'guard-build.log').open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0;defined=obj/'VDebugROBMultiHostTop_defined';cmd=[cxx,'-o',str(defined),*[str(obj/n) for n in ['test.o','debug_rob.o','verilated.o','verilated_dpi.o','verilated_threads.o','VDebugROBMultiHostTop__ALL.a']],str(guard_obj),'-Wl,--wrap=debug_rob_pop_trace','-pthread','-latomic']
 with (d/'guard-link.log').open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0;entry['defined_binary_sha256']=D(defined);entry['defined_link_command']=cmd
 modes=[('oracle',[]),('staged',['+staged']),('wrong-post-inputs',['+staged','+post-inputs']),('wrong-early-output',['+staged','+early-output']),('wrong-writeback-gate',['+staged','+ignore-wb-gate'])]
 if sum(e['kind']=='DebugROBPopTrace' for e in shape['endpoints'])>1:modes.append(('wrong-pop-order',['+staged','+reverse-pop']))
 for name,flags in modes:
  cmd=[str(binary if name=='oracle' else defined)]+flags
  with (d/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  entry['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(d/(name+'.log'))});save();assert r.returncode==0
  if name=='oracle':entry['oracle_sha256']=D(d/'oracle.log')
  elif name=='staged':
   expected,count=semantic(d/'oracle.log');actual,actual_count=semantic(d/'staged.log');assert actual==expected and actual_count==count and count>0,shape['name']
   entry['defined_valid_trace_checks']=count
   for line in (d/'staged.log').read_text().splitlines():
    words=[int(x,16) for x in line.split()[2:]]
    for i in range(0,len(words),25):
     if not words[i]&1:assert not any(words[i:i+25]),'guarded invalid DPI outputs are not zero'
   entry['invalid_outputs_initialized']=True
  else:assert semantic(d/(name+'.log'))[0]!=semantic(d/'oracle.log')[0],(shape['name'],name)
 entry['cycles']=1000;entry['output_words_per_cycle']=25*sum(e['kind']=='DebugROBPopTrace' for e in shape['endpoints']);save();print('Original multi-instance callback staging verified',shape['name'],shape['targets'],flush=True)
record.update(status='passed',all_invocations_finished=True);save()

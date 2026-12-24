from pathlib import Path
import json,hashlib,os,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;ref=root/'automation/config_matrix/reference/debug_rob';load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert load(out/'native-build.json')['status']=='passed'
files=[Path(__file__),out/'test.cpp',out/'oracle.cpp',out/'waveforms.h',out/'shape.h',out/'endpoints.h',out/'ports.h',out/'TransportTop.sv',out/'widget.sv',out/'native/post-fame-model-graph-boundary.sv',out/'native-build.json',out/'backend/generation.json',ref/'debug_rob_cycle_coordinator.h',ref/'source_debug_rob.h',ref/'pop_output_defaults.cc',root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v',root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc']
files += [p for p in (out/'backend').iterdir() if p.is_file()]
files += [p for p in (out/'sdk').rglob('*') if p.is_file()]
pins={str(p):D(p) for p in files};record={'status':'running','input_sha256':pins,'steps':[],'scope':'Exact emitted Shuttle3Wide shim bodies (only request/response alias ports added), two original-style gated clocks, actual current native FAME model and full PeekPoke AXI/MMIO/STEP queue. Production host coordinator + generated literal original SV/DPI backend. Separate-process original concurrent-edge oracle. Wide captures/parity/clock stalls/reset/hart bit31, final and zero horizons. Not original Shuttle/FPU instruction execution or actual production simulation_run/driver integration.','full_matrix_complete':False}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
def run(name,cmd):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});save();print(name,r.returncode,flush=True);return r.returncode
v=str(root/'.conda-env/bin/verilator');cflags='-std=c++17 -O2 -I'+str(out)+' -I'+str(out/'backend')+' -I'+str(ref)+' -I'+str(out/'sdk')
sourceobj=out/'source-obj';cmd=[v,'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','DebugROBSourceTop','--Mdir',str(sourceobj),'-CFLAGS',cflags,'-LDFLAGS','-Wl,--wrap=debug_rob_pop_trace',str(out/'backend/DebugROBSourceTop.sv'),str(root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v'),str(root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc'),str(ref/'pop_output_defaults.cc'),str(out/'oracle.cpp')];assert run('source-build',cmd)==0
assert run('oracle',[str(sourceobj/'VDebugROBSourceTop')])==0
obj=out/'native-obj';libraries=[sourceobj/'VDebugROBSourceTop__ALL.a',sourceobj/'debug_rob.o',sourceobj/'pop_output_defaults.o',sourceobj/'verilated_dpi.o'];pins.update({str(p):D(p) for p in libraries});record['source_binary_sha256']=D(sourceobj/'VDebugROBSourceTop')
cmd=[v,'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','TransportTop','--Mdir',str(obj),'-CFLAGS',cflags+' -I'+str(sourceobj),'-LDFLAGS','-lgmp -Wl,--wrap=debug_rob_pop_trace']+[str(p) for p in [out/'TransportTop.sv',out/'widget.sv',out/'native/post-fame-model-graph-boundary.sv',out/'test.cpp',out/'sdk/bridges/peek_poke.cc',out/'sdk/core/widget.cc',out/'sdk/core/timing.cc']+libraries];assert run('native-build',cmd)==0
binary=obj/'VTransportTop';record['native_binary_sha256']=D(binary)
for name,flags,want in [('positive',[],0),('zero',['+zero'],0),('fault-truncated-response',['+truncate-response'],1),('fault-delayed-response',['+delay-response'],1),('fault-ignored-clock-gates',['+ignore-gates'],1),('fault-missing-pop-negedge',['+drop-pop-negedge'],1)]:
 assert run(name,[str(binary),'+oracle='+str(out/'oracle.log')]+flags)==want,(out/(name+'.log')).read_text()[-3000:]
 text=(out/(name+'.log')).read_text()
 if want:assert 'native captured trace differs from original source oracle' in text,text
 else:
  coverage=json.loads(next(l for l in text.splitlines() if l.startswith('{')));record[name+'_coverage']=coverage
  if name=='positive':assert coverage['steps']==1000 and coverage['full_trace_word_checks']==75000 and coverage['valid_trace_checks']>100 and coverage['r_stalls']>100 and coverage['b_stalls']>100
 save()
record.update(status='passed',all_invocations_finished=True);save()

from pathlib import Path
import json,subprocess,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;prior=root/'.local/config-matrix/debug-rob-native-transport-20261122';ref=root/'automation/config_matrix/reference/debug_rob';load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
proof=load(prior/'verification.json');assert proof['status']=='passed' and all(D(f)==h for f,h in proof['input_sha256'].items())
s=(prior/'test.cpp').read_text();start=s.index(' io.arm(stimulus(0,0,true));');end=s.index('\n peek_poke_t peek',start);s=s[:start]+s[end:];s=s.replace('require(coor.settle([](){return true;}),"initial settle")','unsigned startupService=0;require(coor.settle([&](){io.idle(2);return ++startupService<1000;}),"initial precise snapshot unavailable without a target STEP")');s=s.replace('io.edges==cycle+2','io.edges==cycle+1').replace('io.logical()==cycle+2','io.logical()==cycle+1');test=out/'raw-start.cpp';test.write_text(s)
native=prior/'native-obj';source=prior/'source-obj';parts=[native/n for n in ['peek_poke.o','widget.o','timing.o','VTransportTop__ALL.a']]+[source/n for n in ['VDebugROBSourceTop__ALL.a','debug_rob.o','pop_output_defaults.o','verilated_dpi.o']]+[native/n for n in ['verilated.o','verilated_threads.o']]
includes=[prior,prior/'backend',ref,prior/'sdk',native,source,root/'.conda-env/share/verilator/include',root/'.conda-env/share/verilator/include/vltstd']
pins={str(p):D(p) for p in [Path(__file__),test,prior/'verification.json',*parts,ref/'debug_rob_cycle_coordinator.h',ref/'source_debug_rob.h']};record={'status':'running','input_sha256':pins,'steps':[],'scope':'Production DebugROB coordinator startup on the actual native FAME/PeekPoke fixture without the prior clock-disabled STEP bootstrap. Determines whether the first precise snapshot is available with zero target credit. Not whole-core or FPGA runtime proof.','full_matrix_complete':False}
def save():
 assert all(D(f)==h for f,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
def run(name,cmd):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});save();print(name,r.returncode,flush=True);return r.returncode
cmd=[str(root/'.conda-env/bin/x86_64-conda-linux-gnu-c++'),'-std=c++17','-O2',*['-I'+str(p) for p in includes],str(test),*map(str,parts),'-lgmp','-Wl,--wrap=debug_rob_pop_trace','-pthread','-latomic','-o',str(out/'raw-start')];assert run('build',cmd)==0
for name,flags in [('zero',['+zero']),('positive',[])]:
 rc=run(name,[str(out/'raw-start'),'+oracle='+str(prior/'oracle.log'),*flags]);record[name+'_returncode']=rc;save()
 if rc:record.update(status='failed_startup',error=(out/(name+'.log')).read_text()[-3000:]);save();raise SystemExit(1)
 record[name+'_coverage']=json.loads(next(l for l in (out/(name+'.log')).read_text().splitlines() if l.startswith('{')))
record.update(status='passed',all_invocations_finished=True);save()

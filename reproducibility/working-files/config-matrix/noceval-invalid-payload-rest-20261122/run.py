from pathlib import Path
import json,hashlib,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;prior=root/'.local/config-matrix/noceval-original-runtime-v2-20261122';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());resource=root/'generators/constellation/src/main/resources';pins={str(p):D(p) for p in [Path(__file__),out/'guard.cc',resource/'csrc/TrafficEval.cpp',resource/'vsrc/TrafficEval.v',root/'generators/constellation/src/main/scala/router/IngressUnit.scala']};record={'status':'running','input_sha256':pins,'cases':[],'scope':'Diagnose original invalid ingress DPI payload outputs. Compare exact same original NoC binaries/objects with raw callbacks, zero defaults or previous-value defaults. Source and all traffic parameters unchanged. Defining formerly uninitialized outputs may affect ready and hence timing; no behavior equivalence or FireSim support claim implied.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
for i in range(5,9):
 name='EvalTestConfig%02d'%i;obj=prior/name/'obj';objects=[obj/p for p in ['test.o','TrafficEval.o','verilated.o','verilated_dpi.o','verilated_vpi.o','verilated_threads.o','VEvalHarness__ALL.a']]+[prior/name/'netrace.o'];assert all(p.is_file() for p in objects),objects;pins.update({str(p):D(p) for p in objects});case={'target':name,'steps':[]};record['cases'].append(case);save()
 for mode,extra in [('zero',[]),('hold',['-DHOLD_INVALID_PAYLOAD'])]:
  binary=out/(name+'-'+mode);cmd=[str(root/'.conda-env/bin/x86_64-conda-linux-gnu-c++'),'-std=c++17','-O2',*extra,str(out/'guard.cc'),*map(str,objects),'-Wl,--wrap=ingress_tick','-pthread','-latomic','-o',str(binary)]
  with (out/(name+'-'+mode+'-build.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
  assert r.returncode==0,(out/(name+'-'+mode+'-build.log')).read_text()[-2500:]
  with (out/(name+'-'+mode+'.log')).open('w') as log:r=subprocess.run([str(binary)],cwd=root,stdout=log,stderr=subprocess.STDOUT)
  text=(out/(name+'-'+mode+'.log')).read_text();original=(prior/name/'original.log').read_text();report=lambda s:[l for l in s.splitlines() if l.startswith(('Min throughput:','Median latency:','Max latency:','{'))]
  case['steps'].append({'mode':mode,'build_command':cmd,'returncode':r.returncode,'binary_sha256':D(binary),'log_sha256':D(out/(name+'-'+mode+'.log')),'original_summary':report(original),'defined_summary':report(text),'summary_matches_original':report(original)==report(text)});save();print(name,mode,r.returncode,report(text),flush=True)
record.update(status='collected_invalid_payload_experiment',all_invocations_finished=True);save()

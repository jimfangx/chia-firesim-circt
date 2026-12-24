from pathlib import Path
from datetime import datetime,timezone
import collections,hashlib,json,re,shutil

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads((out/p).read_text())
build=load('build-result.json')
assert build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved']
for key in ['source_sha256','protected_sha256']:
 assert all(digest(p)==h for p,h in build[key].items())
assert load('core-ctest.json')['returncode']==0
assert digest(out/'LastTest.core.log')==load('core-ctest.json')['last_test_sha256']
reference=load('rtl-reference-v2/generation.json')
assert reference['complete'] and reference['compile_returncode']==0 and reference['protected_preserved']
for key in ['source_sha256','classpath_sha256','class_sha256']:
 assert all(digest(p)==h for p,h in reference[key].items())
assert len(reference['runs'])==10
for row in reference['runs']:
 assert row['returncode']==0 and all(digest(p)==h for p,h in row['products'].items())
assert load('programming-reference-verification.json')['status']=='source_reference_passed_native_attachment_pending'
historical=load('core-rtl-v2/verification.json')
assert len(historical['runs'])==4 and all(c['returncode']==0 for c in historical['runs'])
assert {c['case']for c in historical['runs']}=={'a32-p10-llc1','a32-p32-llc1','a35-p10-llc1','a35-p32-llc1'}
assert not historical['passed'] # Fifth, bare control had an observation-name error.
bare=load('core-rtl-bare/verification.json');assert bare['passed'] and len(bare['runs'])==1
cases=[];driver_bindings={}
for group,record in [('core-rtl-v2',historical),('core-rtl-bare',bare)]:
 for row in record['runs']:
  for p,h in row['sha256'].items():
   if Path(p).name=='FASEDLatencyPipeTimingModelRTLTest.py' and digest(p)!=h:
    snapshot=out/group/'driver.py';assert digest(snapshot)==h
    driver_bindings[p]={'snapshot':str(snapshot),'sha256':h,'reason':'Preserved executed driver before correcting optimized-away bare-pipe observations; four LLC runs were already terminal and passed.'}
   else:assert digest(p)==h
  folder=out/group/row['case'];text=(folder/'run.log').read_text();assert text.startswith('PASS ')
  coverage={n:int(v,16 if n in ['phases','states'] else 10)for n,v in re.findall(r'(\w+)=([0-9a-f]+)',text.splitlines()[0])}
  assert coverage['AR']==coverage['R'] and coverage['AW']==coverage['B'] and coverage['phases']==4095
  if row['case'].endswith('llc1'):assert coverage['states']==255 and coverage['hits']>100 and coverage['dirty']>20
  cases.append({'case':row['case'],'coverage':coverage,'source_receipt':str(out/group/'verification.json'),
   'source_receipt_sha256':digest(out/group/'verification.json'),'run_log_sha256':digest(folder/'run.log'),
   'simulator_sha256':digest(folder/'obj/Vtb'),'native_test_sha256':record['native_test_sha256']})
runtime=load('runtime-limits/verification.json');mutation=load('bad-gate/verification.json')
assert runtime['status']==mutation['status']=='passed' and runtime['returncode']==0 and mutation['returncode']!=0
assert 'field=targetCycle' in mutation['diagnostic']
for row in [runtime,mutation]:assert all(digest(p)==h for p,h in row['input_sha256'].items())
cases.append({'case':'a32-p32-llc1-runtime-limits','coverage':runtime['coverage'],
 'source_receipt':str(out/'runtime-limits/verification.json'),'source_receipt_sha256':digest(out/'runtime-limits/verification.json'),
 'run_log_sha256':digest(out/'runtime-limits/run.log'),'simulator_sha256':digest(out/'runtime-limits/obj/Vtb')})
assert sum(c['coverage']['cycles']for c in cases)==248220
assert sum(c['coverage']['checks']for c in cases)==17096108
previous=json.loads((out.parent/'fased-optional-edge/build-result.json').read_text())
changed=[Path(p)for p,h in build['source_sha256'].items()if previous['source_sha256'].get(p)!=h]
extra=[Path(p)for p in reference['source_sha256']]
extra+=[root/'sims/firesim/sim/goldengate-circt/test/Transforms/FASEDLatencyPipeTimingModelRTLTest.py']
snapshot=out/'core-source-snapshot';snapshot.mkdir(exist_ok=True);hashes={}
for p in sorted(set(changed+extra)):
 rel=p.relative_to(root);dst=snapshot/rel;dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():assert digest(dst)==digest(p)
 else:shutil.copyfile(p,dst)
 hashes[str(rel)]=digest(p)
(snapshot/'manifest.json').write_text(json.dumps({'sha256':hashes,'scope':'Timing-core implementation epoch; production attachment pending.'},indent=2)+'\n')
evidence=['build-result.json','core-ctest.json','LastTest.core.log','rtl-reference-v2/generation.json',
 'core-rtl-v2/verification.json','core-rtl-v2/driver.py','core-rtl-bare/verification.json',
 'runtime-limits/verification.json','bad-gate/verification.json','programming-reference-verification.json',
 'core-source-snapshot/manifest.json']
record={'status':'valid_traffic_timing_core_verified_production_pending',
 'scope':'Original LatencyPipe with real single-bank LLC, SplitTransaction memory-write pairing, target runtime-limit counters, latency queues, response release and statistics. Finite stateful timing-core evidence; no full-design/profile/platform coverage credited.',
 'native_source_epoch':str(snapshot/'manifest.json'),'native_source_epoch_sha256':digest(snapshot/'manifest.json'),
 'native_ctests_passed':1,'construction_variants':12,'atomic_negative_cases':42,
 'original_source_timing_geometries':5,'original_source_programming_schemas':5,
 'llc_register_words':29,'bare_register_words':21,
 'stateful_cases':cases,'stateful_cycles':248220,'stateful_checks':17096108,
 'historical_executed_driver_bindings':driver_bindings,
 'runtime_limit_coverage':runtime['coverage'],'bad_clock_enable_mutation_rejected':True,
 'source_assertions_kept_enabled':True,'protected_preserved':True,
 'pending':['Add original MemoryModelMonitor accepted-burst length assertions and negative checks.',
 'Attach timing core to production FASED token/functional boundaries, including per-model naming and atomic contracts.',
 'Implement original29-word programming/status bank and runtime register/driver-header layout.',
 'Enable exact LBP32R32WLLC4MB profile selection in all compiler/platform paths.',
 'Validate complete named designs across memory/counter/assertion/platform matrix and preserve legacy outputs.'],
 'production_supported':False,'full_matrix_complete':False,
 'evidence_sha256':{str(out/p):digest(out/p)for p in evidence},
 'completed_utc':datetime.now(timezone.utc).isoformat()}
(out/'core-verification.json').write_text(json.dumps(record,indent=2)+'\n')
status_path=root/'.local/config-matrix/status.json';status=json.loads(status_path.read_text())
status['latency_pipe_llc_work']={**record,'verification':str(out/'core-verification.json'),
 'verification_sha256':digest(out/'core-verification.json')}
status['next_observed_gap']={'gap':'LBP32R32WLLC4MB production bridge and29-word MMIO/header integration',
 'reference':str(out/'core-verification.json'),'native_support_pending':True,'pending':record['pending']}
status['last_goal_turn_classification']={'classification':'progress','utc':record['completed_utc'],
 'evidence':['FASED optional-edge checkpoint finalized with source/RTL/SDK and legacy controls.',
 'Repaired seven-core ClusterConfig now compiled+SDK across all ten baseline platforms on its pinned epoch.',
 'LatencyPipe+LLC timing core implemented and compared with original source for248220 cycles/17096108checks; dynamic limits and bad-gate mutation validated.',
 'Full production LatencyPipe+LLC profile integration and broader configuration matrix remain incomplete.'],
 'full_matrix_complete':False}
status['updated_utc']=record['completed_utc'];status_path.write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps({'status':record['status'],'cycles':record['stateful_cycles'],'checks':record['stateful_checks'],
 'production_supported':False,'full_matrix_complete':False}),flush=True)

from pathlib import Path
import collections,hashlib,itertools,json,re,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'))
from verify_blackboxes import audit
from hardware_fidelity import compare
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text())
terminal=load(out/'terminal.json');summary=load(out/'summary.json');sdk=load(out/'sdk/verification.json')
assert terminal['all_invocations_finished'] and terminal['native_returncode']==terminal['sdk_returncode']==0
assert summary['selection_complete'] and summary['counts']=={'compiled':168} and summary['planned_rows']==168
assert sdk['status']=='passed' and sdk['selection_complete'] and sdk['verified_rows']==168
assert all(D(p)==h for p,h in terminal['input_sha256'].items())
assert D(terminal['compiler']['path'])==terminal['compiler']['sha256']
manifest=load(root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json')
memories=[x for x in manifest['axes']['memory'] if x];assert len(memories)==14
expected=set(itertools.product(['f2','vitis'],memories,['','WithAutoCounter','WithAutoCounterPrintf'],['','WithSynthAsserts']))
assert len(expected)==168
pins={str(p):D(p) for p in [Path(__file__),out/'terminal.json',out/'summary.json',out/'sdk/verification.json',root/'automation/config_matrix/verify_blackboxes.py',root/'automation/config_matrix/hardware_fidelity.py']}
seen=set();rows=[];activation=collections.Counter();source=None
for p in sorted(out.glob('rows/*/result.json')):
 r=load(p);s=r['settings'];key=(r['platform'],s['memory'],s['counter'],s['asserts']);assert key in expected and key not in seen;seen.add(key)
 assert r['target']=='chipyard.GCDHLSRocketConfig' and r['status']=='compiled' and r['returncode']==0
 assert r['compiler_sha256']==terminal['compiler']['sha256'] and r['frontend_sha256']==manifest['frontend_sha256']
 assert all(s[n]==v for n,v in {'prints':'','ram':'','threading':'','ila':'','nic_mode':'normal'}.items())
 src=Path(r['input_dir']);candidate=p.parent/'candidate'
 assert all(D(src/n)==h for n,h in r['inputs'].items()) and all(D(candidate/n)==h for n,h in r['products'].items())
 if source is None:
  original=root/'.local/config-matrix/gcd-hls-toolchain-20261122/original-harness/FireSim.fir'
  source=compare(original,src/'FireSim.fir','ChipTop');assert source['status']=='passed' and source['identical_reachable_definitions']==935
 elif source['input_sha256'].get(str((src/'FireSim.fir').resolve())) is None:
  raise AssertionError('more than one source input requires separate fidelity verification')
 receipt=out/'sdk'/r['row_id']/'result.json';rt=load(receipt)
 assert rt['returncode']==0 and rt['compiler_receipt_sha256']==D(p) and rt['original_bridge_constructors_retained'] and rt['memory_origins_bound_to_rtl']
 assert all(D(f)==h for f,h in rt['input_sha256'].items())
 resource=audit(src/'FireSim.fir',src/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
 assert {'HLSGCDAccelBlackBox.v','HLSGCDAccelBlackBox_flow_control_loop_pipe.v'}.issubset(resource['required_files'])
 sv=(candidate/'FireSim-generated.sv').read_text();modules=set(re.findall(r'^module\s+(\w+)',sv,re.M));memory=s['memory']
 timing='latency-pipe' if memory.startswith('LBP') else 'fcfs' if memory.startswith('FCFS') else 'frfcfs'
 if timing=='latency-pipe':
  if memory.endswith('LLC4MB'):assert 'GGFASEDLatencyPipeTimingModel10LLC' in modules
  else:assert 'GGFASEDReadLatency10' in modules and 'GGFASEDWriteLatency10' in modules
  assert 'GGFASEDFCFSCommandScheduler' not in modules and 'GGFASEDFRFCFSCommandScheduler' not in modules
 else:
  wanted='GGFASEDFCFSCommandScheduler' if timing=='fcfs' else 'GGFASEDFRFCFSCommandScheduler';other='GGFASEDFRFCFSCommandScheduler' if timing=='fcfs' else 'GGFASEDFCFSCommandScheduler'
  assert wanted in modules and other not in modules
 assert ('GGFASEDLLCModel' in modules)==memory.endswith('LLC4MB')
 debug=candidate/'post-debug-synthesis-all.json';bridges=[v for v in load(debug) if 'widgetClass' in v]
 counts=collections.Counter(v['widgetClass'] for v in bridges)
 assertion_count=sum(len(v['widgetConstructorKey']['assertMessages']) for v in bridges if v['widgetClass']=='midas.widgets.AssertBridgeModule')
 assert bool(assertion_count)==bool(s['asserts'])
 csv=sum(len(v['widgetConstructorKey']['eventMetadata']) for v in bridges if v['widgetClass']=='midas.widgets.AutoCounterBridgeModule')
 printf=sum(len(v['widgetConstructorKey']['printPorts']) for v in bridges if v['widgetClass']=='midas.widgets.PrintBridgeModule')
 # These original source annotations select no eligible counter events. This
 # scope proves mode handling, not nonempty HLS counter instrumentation.
 assert csv==printf==0
 activation['native_and_sdk_cells']+=1;activation[timing+'_cells']+=1
 if assertion_count:activation['nonempty_assertion_cells']+=1
 if s['counter']:activation['selected_counter_mode_without_eligible_events']+=1
 for f in [p,receipt,debug]:pins[str(f)]=D(f)
 rows.append({'row_id':r['row_id'],'platform':r['platform'],'settings':s,'timing_family_modules_verified':timing,'llc_model_present':memory.endswith('LLC4MB'),'source_assertion_messages':assertion_count,'csv_events':csv,'printf_formats':printf,'resource_audit':resource})
assert seen==expected and len(rows)==168
proofs={}
for name,relative in {'source_target_fidelity':'target-fidelity.json','original_cpp_rtl':'source-rtl/verification.json','native_fame_component_clock_state':'fame-stateful-probe-v2/verification.json'}.items():
 p=root/'.local/config-matrix/gcd-hls-toolchain-20261122'/relative;d=load(p);assert d['status']=='passed' and all(D(f)==h for f,h in d['input_sha256'].items());proofs[name]={'path':str(p),'sha256':D(p)};pins[str(p)]=D(p)
assert all(D(f)==h for f,h in pins.items())
result={'status':'passed','verified_native_sdk_source_and_resource_cells':168,'target':'chipyard.GCDHLSRocketConfig','compiler_sha256':terminal['compiler']['sha256'],'frontend_sha256':manifest['frontend_sha256'],'source_fidelity':source,'source_and_component_proofs':proofs,'activation':dict(activation),'cells':rows,'input_sha256':pins,'scope':'Exact original935-definition Rocket/HLS target, complete vendor top/helper RTL and actual SDK across fourteen memory profiles, three selected counter modes, two assertion modes and F2/Vitis. Timing scheduler family and LLC module presence independently checked in emitted RTL. Source assertions nonempty in all84 selected cells. Both selected counter modes have zero eligible events in this original source; these112 cells do not establish nonempty synthesized HLS counters or printf. Existing real unit-observer checks cover actual activation separately. Full remaining option/platform/target crossbar remains incomplete.','full_matrix_complete':False}
(out/'verification-all168.json').write_text(json.dumps(result,indent=2)+'\n');print('HLS168 verified',dict(activation),flush=True)

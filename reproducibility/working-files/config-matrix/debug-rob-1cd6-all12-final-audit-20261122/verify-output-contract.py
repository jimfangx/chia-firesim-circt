from pathlib import Path
import json,hashlib,itertools,collections,sys
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;cache={};load=lambda p:json.loads(Path(p).read_text())
def D(p):
 p=str(Path(p).resolve())
 if p not in cache:cache[p]=hashlib.sha256(Path(p).read_bytes()).hexdigest()
 return cache[p]
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix;matrix.digest=D
seen=set();rows=[];proofpaths=[Path(matrix.__file__),Path(matrix.publication.__file__)];activation=collections.Counter();compiler=None
for name,platform in [('debug-rob-1cd6-instrumentation-20261122','f2'),('debug-rob-1cd6-vitis-instrumentation-20261122','vitis')]:
 directory=base/name;f=directory/'first6-verification.json';j=load(f);assert j['status']=='passed_native_SDK_resources_genuine_activation' and j['verified_cells']==6;proofpaths.append(f)
 for p,h in j['input_sha256'].items():assert D(p)==h
 for proof in j['rows']:
  rf=directory/'rows'/proof['row_id']/'result.json';r=load(rf);assert r['status']=='compiled' and r['returncode']==0 and r['platform']==platform and r['target']=='chipyard.ShuttleCosimConfig';assert D(rf)==proof['native_receipt_sha256'];assert D(r['command'][0])==r['compiler_sha256'];compiler=compiler or r['compiler_sha256'];assert r['compiler_sha256']==compiler
  for n,h in r['inputs'].items():assert D(Path(r['input_dir'])/n)==h
  complete,error=matrix.complete_files(rf.parent/'candidate',platform);assert not error and complete==r['products']
  for n,h in r['products'].items():assert D(rf.parent/'candidate'/n)==h
  sf=directory/'sdk'/r['row_id']/'result.json';s=load(sf);assert s['returncode']==0 and D(sf)==proof['SDK_receipt_sha256'] and s['compiler_receipt_sha256']==D(rf)
  for p,h in s['input_sha256'].items():assert D(p)==h
  assert s['original_bridge_constructors_retained'] and s['memory_origins_bound_to_rtl'];resource=proof['source_resource_audit'];assert resource['status']=='passed'
  for p,h in resource['input_sha256'].items():assert D(p)==h
  settings=r['settings'];key=(platform,settings['counter'],settings['asserts']);assert key not in seen;seen.add(key);assert bool(proof['csv_events'])==(settings['counter']=='WithAutoCounter');assert bool(proof['original_counter_printf_formats'])==(settings['counter']=='WithAutoCounterPrintf');assert bool(proof['assertion_messages'])==bool(settings['asserts']);activation['CSV_cells']+=bool(proof['csv_events']);activation['Printf_cells']+=bool(proof['original_counter_printf_formats']);activation['assertion_cells']+=bool(proof['assertion_messages'])
  if not settings['counter'] and not settings['asserts']:
   ref=directory/('disabled-original-reference-'+platform) if platform=='vitis' else directory/'disabled-original-reference';expected_payloads=set(r['products'])-{'post-bridge-extraction-all.json','firrtl_black_box_resource_files.f'};assert set(proof['disabled_original_hardware_identity'])==expected_payloads
   for n,h in proof['disabled_original_hardware_identity'].items():assert D(ref/n)==h==r['products'][n]
  rows.append({'platform':platform,'settings':settings,'native_receipt':str(rf),'native_receipt_sha256':D(rf),'SDK_receipt_sha256':D(sf),'csv_events':proof['csv_events'],'counter_Printf_formats':proof['original_counter_printf_formats'],'assertion_messages':proof['assertion_messages']})
assert seen==set(itertools.product(['f2','vitis'],['','WithAutoCounter','WithAutoCounterPrintf'],['','WithSynthAsserts']));j={'status':'passed_independent_current1cd6_all12_genuine_instrumentation_recovery','compiler_sha256':compiler,'verified_cells':12,'input_sha256':{str(p):D(p) for p in [Path(__file__),*proofpaths]},'rows':rows,'activation':dict(activation),'distinct_artifacts_hashed':len(cache),'scope':'Original source-backed ShuttleCosimConfig on F2 and Vitis, all three actual counter modes times both assertion modes. Independently revalidate native products, SDK/source deps, resource bytes, actual activation and the entire platform-specific required disabled payload set on the same compiler, including Vitis clock/IP collateral. Same cells at older compiler epochs remain separate; this does not add them twice to unique matrix coverage or complete the old67ec900grid. Other targets, memory options, platforms and whole firmware/FPGA behavior remain incomplete.','full_matrix_complete':False};(out/'verification.json').write_text(json.dumps(j,indent=2)+'\n');print(j['status'],12,len(cache),'artifacts',flush=True)

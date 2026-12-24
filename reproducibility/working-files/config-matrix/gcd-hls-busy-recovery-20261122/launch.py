from pathlib import Path
from datetime import datetime,timezone
import collections,itertools,json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text())
proof=root/'.local/config-matrix/hls-external-dependencies-v2-20261122';compiler=load(proof/'compiler.json');assert D(compiler['path'])==compiler['sha256']
assert load(proof/'ctest-result.json')['returncode']==0 and load(proof/'source-graph-verification.json')['status']=='passed'
assert load(proof/'direct-protocol/verification.json')['status']=='passed' and load(proof/'contract-negatives.json')['status']=='passed'
observer=load(out/'source-observer.json');assert observer['status']=='passed' and all(D(f)==h for f,h in observer['input_sha256'].items())
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json';manifest=load(inventory);target=next(t for t in manifest['targets'] if t['name']=='chipyard.GCDHLSRocketConfig')
source=out/'input';dest=out/'inputs'/matrix.input_identity(manifest,target);dest.parent.mkdir(exist_ok=True);shutil.copytree(source,dest)
products={str(p.relative_to(dest)):D(p) for p in dest.rglob('*') if p.is_file()}
original=load(root/'.local/config-matrix/gcd-hls-toolchain-20261122/elaboration-results.json');step=next(s for s in original['elaborations'] if s['name']=='firesim-harness')
matrix.write_json(dest/'result.json',{'status':'elaborated','input_schema':matrix.INPUT_SCHEMA,'target':target['name'],'configs':target['configs'],'products':products,'resources':step['resources'],'original_elaboration':step,'annotation_overlay':{'path':str(out/'source-observer.json'),'sha256':D(out/'source-observer.json')},'scope':'Original elaboration followed by metadata-only busy observer. Source command belongs to original elaboration, final products to explicit annotation overlay; all original module definitions retained.'})
memories=[m for m in manifest['axes']['memory'] if m];assert len(memories)==14
pins={str(p):D(p) for p in [Path(__file__),out/'source-observer.json',inventory,proof/'compiler.json',proof/'source-graph-verification.json',proof/'ctest-result.json',proof/'direct-protocol/verification.json',proof/'contract-negatives.json']+[root/'automation/config_matrix'/n for n in ['matrix.py','chipyard_matrix.py','control_matrix.py','extended_matrix.py','verify_sdk.py','verify_blackboxes.py']]}
base=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--target',target['name'],'--platform','f2','--platform','vitis','--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
phases=[{'name':'first6','memories':['FRFCFS16GBQuadRank'],'asserts':['WithSynthAsserts'],'planned_cells':6},{'name':'all168','memories':memories,'asserts':['','WithSynthAsserts'],'planned_cells':168}]
record={'compiler':compiler,'source_observer':observer['event'],'input_sha256':pins,'phases':phases,'started_utc':datetime.now(timezone.utc).isoformat(),'all_invocations_finished':False,'scope':'Recovery on distinct compiler with exact two-file HLS dependency contract. Original2passes4failures retained separately. Original HLS target with metadata-only original busy-cycle event, fourteen memory profiles x three counter modes x two assertion modes x F2/Vitis. Actual activation, source, SDK and resource audits are required. No whole software/FPGA execution claim; full Chipyard crossbar incomplete.','full_matrix_complete':False}
def save():
 assert all(D(f)==h for f,h in pins.items());matrix.write_json(out/'launch.json',record)
save()
for phase in phases:
 cmd=base.copy()
 for memory in phase['memories']:cmd+=['--axis','memory='+memory]
 for counter in ['','WithAutoCounter','WithAutoCounterPrintf']:cmd+=['--axis','counter='+counter]
 for a in phase['asserts']:cmd+=['--axis','asserts='+a]
 phase['command']=cmd;save()
 with (out/('native-'+phase['name']+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['native_returncode']=p.returncode;save();assert p.returncode==0
 shutil.copy2(out/'summary.json',out/('summary-'+phase['name']+'.json'))
 sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
 with (out/('sdk-'+phase['name']+'.log')).open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase.update(sdk_command=sdk,sdk_returncode=s.returncode);save();assert s.returncode==0
 shutil.copy2(out/'sdk/verification.json',out/('sdk-'+phase['name']+'.json'))
 activation=collections.Counter();rows=[];seen=set();expected=set(itertools.product(['f2','vitis'],phase['memories'],['','WithAutoCounter','WithAutoCounterPrintf'],phase['asserts']))
 for f in out.glob('rows/*/result.json'):
  row=load(f);setting=row['settings']
  if setting['memory'] not in phase['memories'] or setting['asserts'] not in phase['asserts']:continue
  key=(row['platform'],setting['memory'],setting['counter'],setting['asserts']);assert key in expected and key not in seen;seen.add(key)
  assert row['status']=='compiled' and row['returncode']==0 and all(D(dest/n)==h for n,h in row['inputs'].items())
  candidate=f.parent/'candidate';assert all(D(candidate/n)==h for n,h in row['products'].items())
  debug=candidate/'post-debug-synthesis-all.json';bridges=[a for a in load(debug) if 'widgetClass' in a]
  csv=[e for a in bridges if a['widgetClass']=='midas.widgets.AutoCounterBridgeModule' for e in a['widgetConstructorKey']['eventMetadata'] if 'configmatrix_hls_busy_cycles' in e['label']]
  prints=[p['format'] for a in bridges if a['widgetClass']=='midas.widgets.PrintBridgeModule' for p in a['widgetConstructorKey']['printPorts'] if 'configmatrix_hls_busy_cycles' in p['format']]
  assert len(csv)==(1 if setting['counter']=='WithAutoCounter' else 0)
  assert len(prints)==(1 if setting['counter']=='WithAutoCounterPrintf' else 0)
  if csv:assert csv[0]['width']==1;activation['nonempty_csv_cells']+=1
  if prints:activation['nonempty_counter_printf_cells']+=1
  asserts=sum(len(a['widgetConstructorKey']['assertMessages']) for a in bridges if a['widgetClass']=='midas.widgets.AssertBridgeModule');assert bool(asserts)==bool(setting['asserts'])
  if asserts:activation['nonempty_assertion_cells']+=1
  rt=out/'sdk'/row['row_id']/'result.json';check=load(rt);assert check['returncode']==0 and check['compiler_receipt_sha256']==D(f) and all(D(n)==h for n,h in check['input_sha256'].items())
  resource=audit(dest/'FireSim.fir',dest/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
  unchanged={}
  if not setting['counter']:
   original_out=root/'.local/config-matrix/gcd-hls-memory-counter-crossbar-20261122'
   original_file=next(n for n in original_out.glob('rows/*/result.json') if (lambda r:r['platform']==row['platform'] and r['settings']==setting)(load(n)))
   original_row=load(original_file);assert original_row['status']=='compiled'
   for name,h in row['products'].items():
    if name in ['post-bridge-extraction-all.json','firrtl_black_box_resource_files.f']:continue
    assert D(original_file.parent/'candidate'/name)==original_row['products'][name]==h,name;unchanged[name]=h
  rows.append({'observer_disabled_hardware_identity':unchanged,'row_id':row['row_id'],'platform':row['platform'],'settings':setting,'csv_events':len(csv),'counter_printf_formats':len(prints),'assertion_messages':asserts,'resource_audit':resource,'receipt_sha256':D(f),'sdk_receipt_sha256':D(rt),'debug_sha256':D(debug)})
 assert seen==expected and len(rows)==phase['planned_cells']
 matrix.write_json(out/('verification-'+phase['name']+'.json'),{'status':'passed','verified_cells':len(rows),'activation':dict(activation),'source_observer_receipt_sha256':D(out/'source-observer.json'),'input_sha256':pins,'rows':rows,'full_matrix_complete':False})
 phase['fully_verified']=True;save();print('Actual original HLS busy observer phase verified',phase['name'],len(rows),dict(activation),flush=True)
record['all_invocations_finished']=True;save()

from pathlib import Path
import itertools,json,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
load=lambda p:json.loads(Path(p).read_text());D=matrix.digest
inventory=root/'.local/config-matrix/debug-rob-public-frontend-20261122/inventory.json';manifest=load(inventory)
proof=root/'.local/config-matrix/source-wiring-hoist-20261122';compiler=load(proof/'compiler.json');assert D(compiler['path'])==compiler['sha256']
assert load(proof/'ctest-result.json')['returncode']==0 and load(proof/'runtime/verification.json')['status']=='passed'
assert load(root/'.local/config-matrix/debug-rob-multilane-gated-source-20261122/verification.json')['status']=='passed'
targets=['chipyard.ShuttleCosimConfig','chipyard.Shuttle3WideCosimConfig','chipyard.dmiShuttleCosimConfig','chipyard.GENV256D128ShuttleCosimConfig','chipyard.MINV128D64RocketCosimConfig']
platforms=list(manifest['platforms']);assert len(platforms)==10
base=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for t in targets:base+=['--target',t]
pins={str(p):D(p) for p in [Path(__file__),inventory,root/'automation/config_matrix/debug_rob_frontend.py',root/'automation/config_matrix/reference/debug_rob/DebugROBHostBridge.scala',proof/'compiler.json',proof/'ctest-result.json',proof/'runtime/verification.json']}
record={'status':'running','compiler':compiler,'input_sha256':pins,'phases':[],'scope':'Reusable public frontend, all five original DebugROB targets, F2 then all ten platform baselines. Every completed phase requires native, SDK, metadata and source-resource closure checks. Source shim/native transport/full runtime coordinator and real firmware execution remain pending; no bitstream or FPGA claim. Full original matrix unchanged.','full_matrix_complete':False}
def save():
 assert all(D(f)==h for f,h in pins.items());matrix.write_json(out/'launch.json',record)
save()
for name,selected in [('first5',['f2']),('all50',platforms)]:
 cmd=base.copy()
 for platform in selected:cmd+=['--platform',platform]
 phase={'name':name,'command':cmd,'planned_cells':5*len(selected)};record['phases'].append(phase);save()
 with (out/(name+'-native.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['native_returncode']=r.returncode;save();summary=load(out/'summary.json');assert r.returncode==0 and summary['counts']=={'compiled':5*len(selected)} and summary['selection_complete'],summary
 matrix.write_json(out/(name+'-summary.json'),summary)
 cmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
 with (out/(name+'-sdk.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['sdk_returncode']=r.returncode;save();assert r.returncode==0
 sdk=load(out/'sdk/verification.json');assert sdk['status']=='passed' and sdk['verified_rows']==5*len(selected);matrix.write_json(out/(name+'-sdk.json'),sdk)
 rows=[];seen=set();expected=set(itertools.product(targets,selected))
 for f in out.glob('rows/*/result.json'):
  row=load(f);key=(row['target'],row['platform']);assert key in expected and key not in seen;seen.add(key);assert row['status']=='compiled'
  source=Path(row['input_dir']);candidate=f.parent/'candidate';meta_files=list(source.glob('*.debugrob.json'));assert len(meta_files)==1;meta=load(meta_files[0]);assert meta['trace_width']==774
  pp=[a['widgetConstructorKey'] for a in load(source/'FireSim.anno.json') if a.get('widgetClass')=='midas.widgets.PeekPokeBridgeModule'];assert len(pp)==1
  widths={a['name']:a['fieldWidth'] for a in pp[0]['pokes']+pp[0]['peeks']}
  for ep in meta['endpoints']:
   assert widths[ep['request']]==ep['request_width']
   if ep['response']:assert widths[ep['response']]==ep['response_width']==774
  assert len(meta['endpoints'])==({'chipyard.Shuttle3WideCosimConfig':12,'chipyard.MINV128D64RocketCosimConfig':5}.get(row['target'],9))
  resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);assert resource['status']=='passed' and all(not n.startswith('DebugROB') for n in resource['active_source_external_modules'])
  sp=out/'sdk'/row['row_id']/'result.json';s=load(sp);assert s['returncode']==0 and s['compiler_receipt_sha256']==D(f)
  rows.append({'target':row['target'],'platform':row['platform'],'row_id':row['row_id'],'receipt_sha256':D(f),'sdk_receipt_sha256':D(sp),'endpoint_count':len(meta['endpoints']),'metadata_sha256':D(meta_files[0]),'resource_audit':resource})
 assert seen==expected
 matrix.write_json(out/(name+'-verification.json'),{'status':'passed_native_sdk_resources_metadata','verified_cells':len(rows),'input_sha256':pins,'rows':rows,'full_runtime_support_complete':False,'full_matrix_complete':False})
 phase['fully_audited_native_sdk_resources']=True;save();print('Public source DebugROB phase verified',name,len(rows),flush=True)
record.update(status='passed_native_sdk_resources',all_invocations_finished=True);save()

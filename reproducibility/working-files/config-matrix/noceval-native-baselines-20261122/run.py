from pathlib import Path
import json,hashlib,subprocess,sys,shutil,itertools
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));from noceval_fidelity import verify;from verify_blackboxes import audit
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());front=root/'.local/config-matrix/noceval-frontend-v2-20261122';inventory=front/'inventory.json';manifest=load(inventory);compiler=load(root/'.local/config-matrix/source-wiring-hoist-20261122/compiler.json');assert D(compiler['path'])==compiler['sha256'];first=root/'.local/config-matrix/noceval-native-first-v2-20261122';assert load(first/'verification.json')['status']=='passed_first_native_SDK_resources_metadata' and load(first/'source-fidelity/verification.json')['status']=='passed'
for d in (first/'inputs').iterdir():
 if d.is_dir():dest=out/'inputs'/d.name;dest.parent.mkdir(exist_ok=True);shutil.copytree(d,dest)
targets=['constellation.test.EvalTestConfig%02d'%i for i in range(9)];platforms=list(manifest['platforms']);assert len(platforms)==10
pins={str(p):D(p) for p in [Path(__file__),inventory,front/'build-result.json',front/'frontend-build.json',root/'automation/config_matrix/noceval_frontend.py',root/'automation/config_matrix/noceval_fidelity.py',root/'automation/config_matrix/reference/NoCEvalHostBridge.scala',first/'verification.json',first/'source-fidelity/verification.json']};record={'status':'running','input_sha256':pins,'compiler':compiler,'phases':[],'scope':'All nine original NoCEval source-backed compositions, F2 first then all ten platform baselines. Native, SDK, original NoC/queue/config fidelity and source resource closure required. Host source positive-edge timing, full-network differential and remaining option axes remain separate and incomplete; original raw reference failures retained.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
base=['python3',str(root/'automation/config_matrix/constellation_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for t in targets:base+=['--target',t]
for name,selected in [('first9',['f2']),('all90',platforms)]:
 cmd=base.copy()
 for p in selected:cmd+=['--platform',p]
 phase={'name':name,'planned_rows':9*len(selected),'command':cmd};record['phases'].append(phase);save()
 with (out/(name+'-native.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['native_returncode']=r.returncode;save();assert r.returncode==0;summary=load(out/'summary.json');assert summary['selection_complete'] and summary['counts']=={'compiled':phase['planned_rows']},summary;shutil.copy2(out/'summary.json',out/(name+'-summary.json'))
 cmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
 with (out/(name+'-sdk.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['sdk_returncode']=r.returncode;save();assert r.returncode==0;sdk=load(out/'sdk/verification.json');assert sdk['status']=='passed' and sdk['verified_rows']==phase['planned_rows'];shutil.copy2(out/'sdk/verification.json',out/(name+'-sdk.json'))
 rows=[];expected=set(itertools.product(targets,selected));seen=set()
 for f in sorted(out.glob('rows/*/result.json')):
  row=load(f);key=(row['target'],row['platform']);assert key in expected and key not in seen;seen.add(key);assert row['status']=='compiled';source=Path(row['input_dir']);candidate=f.parent/'candidate';target=row['target'].rsplit('.',1)[-1];original=root/'.local/config-matrix/constellation-eval-eligibility-20261122'/target;dest=out/'fidelity'/row['row_id']
  if dest.exists():fidelity=load(dest/'verification.json');assert fidelity['status']=='passed' and all(D(p)==h for p,h in fidelity['input_sha256'].items())
  else:fidelity=verify(original/'FireSim.fir',source/'FireSim.fir',dest)
  mf=next(source.glob('*.noceval-host.json'));meta=load(mf);assert meta['schema']==1 and meta['step_clock']=='original_eval_clock_1to1' and meta['callback_phase']=='before_target_posedge' and meta['native_response_registers'];assert all(e['config']==(original/'FireSim.noceval.cfg').read_text()==(source/'FireSim.noceval.cfg').read_text() for e in meta['endpoints'])
  pp=[a['widgetConstructorKey'] for a in load(source/'FireSim.anno.json') if a.get('widgetClass')=='midas.widgets.PeekPokeBridgeModule'];assert len(pp)==1;widths={p['name']:p['fieldWidth'] for p in pp[0]['peeks']+pp[0]['pokes']}
  for e in meta['endpoints']:
   assert widths[e['request']]==e['request_width']==({'ingress':66,'egress':196}[e['kind']]);assert widths[e['response']]==e['response_width']==({'ingress':131,'egress':3}[e['kind']])
  closure=audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);assert closure['status']=='passed' and not any(n.startswith('TrafficEval') for n in closure['active_source_external_modules'])
  sr=out/'sdk'/row['row_id']/'result.json';s=load(sr);assert s['returncode']==0 and s['compiler_receipt_sha256']==D(f);rows.append({'target':row['target'],'platform':row['platform'],'row_id':row['row_id'],'native_receipt_sha256':D(f),'sdk_receipt_sha256':D(sr),'fidelity_receipt_sha256':D(dest/'verification.json'),'unchanged_nonadapter_definitions':fidelity['identical_nonadapter_definitions'],'endpoint_count':len(meta['endpoints']),'metadata_sha256':D(mf),'resource_audit':closure})
 assert seen==expected
 (out/(name+'-verification.json')).write_text(json.dumps({'status':'passed_native_SDK_resources_nonadapter_fidelity','verified_rows':len(rows),'input_sha256':pins,'rows':rows,'host_runtime_support_complete':False,'full_matrix_complete':False},indent=2)+'\n');phase['fully_audited_native_SDK_resources_fidelity']=True;save();print('Original NoCEval native/source fidelity phase verified',name,len(rows),flush=True)
record.update(status='passed_native_SDK_resources_fidelity_all90',all_invocations_finished=True);save()

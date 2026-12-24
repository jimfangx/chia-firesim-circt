from pathlib import Path
import sys,json,hashlib,subprocess,itertools,shutil,tarfile,collections
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
assert json.loads((root / '.local/config-matrix/single-model-donttouch-consumption-20261122/ctest-result.json').read_text())['returncode'] == 0
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text());overlay=root/'.local/config-matrix/debug-rob-observer-inputs-v2-20261122';inventory=overlay/'inventory.json';manifest=load(inventory);selection=load(overlay/'observer-selection.json');assert selection['status']=='passed_annotation_only_original_event_selection';assert all(D(p)==h for p,h in selection['input_sha256'].items());compiler=load(root/'.local/config-matrix/single-model-donttouch-consumption-20261122/compiler.json');assert D(compiler['path'])==compiler['sha256'];baseline=root/'.local/config-matrix/debug-rob-public-matrix-20261122';assert load(root/'.local/config-matrix/debug-rob-all50-final-audit-20261122/verification.json')['status']=='passed_independent_all50_native_SDK_resources_hardware_fidelity_audit';targets=[r['target'] for r in selection['targets']];assert len(targets)==5
(out/'inputs').mkdir()
for q in (overlay/'inputs').iterdir():shutil.copytree(q,out/'inputs'/q.name)
pins={str(p):D(p) for p in [Path(__file__),inventory,overlay/'observer-selection.json',root/'automation/config_matrix/debug_rob_observers.py',root/'.local/config-matrix/debug-rob-all50-final-audit-20261122/verification.json',*list(root/'automation/config_matrix'/n for n in ['matrix.py','chipyard_matrix.py','control_matrix.py','extended_matrix.py','verify_sdk.py','verify_blackboxes.py'])]};record={'status':'running','input_sha256':pins,'compiler':compiler,'phases':[],'scope':'Current1cd6 retained-DontTouch compiler: all six genuine counter/assertion modes on original ShuttleCosim/Vitis. Preserve all original events and audit native products, source resources, SDK and activation. Compare disabled observation against original inputs compiled on this same1cd6, because fixing original DontTouch semantics can legitimately change old67ec RTL. The old67ec all900 sweep remains separate; other targets/platforms/options and full CPU firmware remain pending.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());matrix.write_json(out/'verification.json',record)
def pack_unpublished(f,row):
 candidate=f.parent/'candidate';keep=set(row['products'])|{'post-debug-synthesis-all.json'};files=[p for p in candidate.iterdir() if p.is_file() and p.name not in keep and p.name.startswith('post-') and (p.suffix in ['.fir','.mlir'] or p.name.endswith('-all.json'))];
 if not files:return None
 dest=f.parent/'unpublished-intermediates.tar.gz';assert not dest.exists();hashes={p.name:D(p) for p in files}
 with tarfile.open(dest,'w:gz',compresslevel=1) as archive:
  for p in files:archive.add(p,arcname=p.name,recursive=False)
 with tarfile.open(dest,'r:gz') as archive:
  assert {m.name for m in archive.getmembers()}==set(hashes)
  for name,h in hashes.items():assert hashlib.sha256(archive.extractfile(name).read()).hexdigest()==h
 for p in files:assert D(p)==hashes[p.name];p.unlink()
 receipt={'status':'archived_verified_unpublished_intermediates','archive_sha256':D(dest),'members':hashes,'published_products_retained':list(row['products']),'debug_activation_snapshot_retained':True};matrix.write_json(f.parent/'unpublished-archive.json',receipt);return receipt
save()
phases=[('first6',['chipyard.ShuttleCosimConfig'],['vitis'],[''])]
for name,ts,platforms,memories in phases:
 expected=set(itertools.product(ts,platforms,memories,manifest['axes']['counter'],manifest['axes']['asserts']));phase={'name':name,'planned_cells':len(expected)};record['phases'].append(phase);cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
 for t in ts:cmd+=['--target',t]
 for p in platforms:cmd+=['--platform',p]
 for axis,values in [('memory',memories),('counter',manifest['axes']['counter']),('asserts',manifest['axes']['asserts'])]:
  for value in values:cmd+=['--axis',axis+'='+value]
 phase['native_command']=cmd;save()
 # Only unpublished intermediate FIRRTL/MLIR/annotation dumps are compressed
 # after a row commits. Published files, resources, activation snapshots and
 # SDK dependencies remain in place and retain their exact recorded hashes.
 seen_archives=set()
 with (out/(name+'-native.log')).open('w') as log:
  process=subprocess.Popen(cmd,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  for line in process.stdout:
   log.write(line);log.flush()
   if ' compiled ' in line:
    for f in out.glob('rows/*/result.json'):
     if str(f) in seen_archives:continue
     row=load(f)
     if row['status']=='compiled':pack_unpublished(f,row);seen_archives.add(str(f))
  rc=process.wait()
 phase['native_returncode']=rc;save();assert rc==0,(out/(name+'-native.log')).read_text()[-2000:];summary=load(out/'summary.json');assert summary['selection_complete'] and summary['counts']=={'compiled':len(expected)};shutil.copy2(out/'summary.json',out/(name+'-summary.json'))
 cmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
 with (out/(name+'-sdk.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['sdk_returncode']=r.returncode;save();assert r.returncode==0;sdk=load(out/'sdk/verification.json');assert sdk['status']=='passed' and sdk['verified_rows']==len(expected);shutil.copy2(out/'sdk/verification.json',out/(name+'-sdk.json'));audited=[];seen=set();activation=collections.Counter()
 for f in sorted(out.glob('rows/*/result.json')):
  row=load(f);s=row['settings'];key=(row['target'],row['platform'],s['memory'],s['counter'],s['asserts']);assert key in expected and key not in seen;seen.add(key);assert row['status']=='compiled';source=Path(row['input_dir']);candidate=f.parent/'candidate';assert all(D(source/n)==h for n,h in row['inputs'].items()) and all(D(candidate/n)==h for n,h in row['products'].items());br=[a for a in load(candidate/'post-debug-synthesis-all.json') if 'widgetClass' in a];csv=[e for a in br if a['widgetClass']=='midas.widgets.AutoCounterBridgeModule' for e in a['widgetConstructorKey']['eventMetadata']];prints=[p['format'] for a in br if a['widgetClass']=='midas.widgets.PrintBridgeModule' for p in a['widgetConstructorKey']['printPorts'] if '[AutoCounter]' in p['format']];assert bool(csv)==(s['counter']=='WithAutoCounter') and bool(prints)==(s['counter']=='WithAutoCounterPrintf');assertions=sum(len(a['widgetConstructorKey']['assertMessages']) for a in br if a['widgetClass']=='midas.widgets.AssertBridgeModule');assert bool(assertions)==bool(s['asserts']);assert any(a['widgetClass']=='midas.models.FASEDMemoryTimingModel' for a in br);activation['nonempty_csv_cells']+=bool(csv);activation['nonempty_counter_printf_cells']+=bool(prints);activation['nonempty_assertion_cells']+=bool(assertions);resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);assert resource['status']=='passed' and not any(n.startswith('DebugROB') for n in resource['active_source_external_modules']);sp=out/'sdk'/row['row_id']/'result.json';sr=load(sp);assert sr['returncode']==0 and sr['compiler_receipt_sha256']==D(f);identity={}
  if not s['counter'] and not s['asserts'] and not s['memory']:
   oldf=next(q for q in baseline.glob('rows/*/result.json') if (lambda r:r['target']==row['target'] and r['platform']==row['platform'])(load(q)));old=load(oldf);original_source=Path(old['input_dir']);ref=out/('disabled-original-reference-'+row['platform']);cmd=row['command'].copy();cmd[1]=str(original_source/'FireSim.fir');cmd[cmd.index('--annotation-file')+1]=str(original_source/'FireSim.anno.json');cmd[cmd.index('--output-dir')+1]=str(ref)
   with (out/('disabled-original-reference-'+row['platform']+'.log')).open('w') as log:rr=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
   assert rr.returncode==0;rp,error=matrix.complete_files(ref,row['platform']);assert not error;matrix.write_json(out/('disabled-original-reference-'+row['platform']+'.json'),{'status':'compiled_original_inputs_same_1cd6','command':cmd,'returncode':rr.returncode,'original_input_sha256':{n:D(original_source/n) for n in old['inputs']},'products':rp,'compiler_sha256':compiler['sha256']})
   for n,h in row['products'].items():
    if n in ['post-bridge-extraction-all.json','firrtl_black_box_resource_files.f']:continue
    assert h==rp[n]==D(ref/n),n;identity[n]=h
  audited.append({'target':row['target'],'platform':row['platform'],'settings':s,'row_id':row['row_id'],'native_receipt_sha256':D(f),'SDK_receipt_sha256':D(sp),'csv_events':len(csv),'original_counter_printf_formats':len(prints),'assertion_messages':assertions,'disabled_original_hardware_identity':identity,'source_resource_audit':resource,'debug_snapshot_sha256':D(candidate/'post-debug-synthesis-all.json')})
 assert seen==expected;matrix.write_json(out/(name+'-verification.json'),{'status':'passed_native_SDK_resources_genuine_activation','verified_cells':len(audited),'input_sha256':pins,'activation':dict(activation),'rows':audited,'full_matrix_complete':False});phase['fully_audited']=True;save();print('Original DebugROB memory/counter phase verified',name,len(audited),dict(activation),flush=True)
record.update(status='passed_1cd6_first6_Vitis_native_SDK_resources_genuine_activation',all_invocations_finished=True);save()

from pathlib import Path
import json,hashlib,itertools,sys,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));import verify_blackboxes
cache={};load=lambda p:json.loads(Path(p).read_text())
def D(path):
 p=str(Path(path).resolve())
 if p not in cache:
  h=hashlib.sha256()
  with open(p,'rb') as f:
   for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
  cache[p]=h.hexdigest()
 return cache[p]
def pins(d):
 for p,h in d.get('input_sha256',{}).items():assert D(p)==h,'Changed dependency '+p
verify_blackboxes.digest=D
inventory=base/'constellation-inventory-v2-20261122/inventory.json';manifest=load(inventory);evaluation=base/'constellation-eval-audit-20261122/audit.json';excluded=set(load(evaluation)['excluded_targets']);assert len(excluded)==9
expected_targets={r['name'] for r in manifest['targets']}-excluded;assert len(expected_targets)==104
platforms={'u200','u250','u280','vcu118','f2','f1','nitefury','vitis','corigin','v80'};expected=set(itertools.product(expected_targets,platforms));seen=set();rows=[];targets={};proofpaths=[Path(__file__),base/'constellation-all1040-final-audit-20261122/verify.py',inventory,evaluation,root/'automation/config_matrix/verify_blackboxes.py'];compiler_epochs=set();frontend_epochs=set()
for dirname,number in [('constellation-target-baseline-20261122',1010),('constellation-platform-baseline-20261122',30)]:
 directory=base/dirname;summary=load(directory/'summary.json');sdk=load(directory/'sdk/verification.json');assert summary['selection_complete'] and summary['counts']=={'compiled':number} and summary['planned_rows']==number;assert sdk['status']=='passed' and sdk['verified_rows']==number and sdk['selection_complete'];proofpaths += [directory/'summary.json',directory/'sdk/verification.json']
 files=list(directory.glob('rows/*/result.json'));assert len(files)==number
 for f in sorted(files):
  r=load(f);key=(r['target'],r['platform']);assert key in expected and key not in seen;seen.add(key);assert r['status']=='compiled' and r['returncode']==0 and not r['timeout'];compiler_epochs.add(r['compiler_sha256']);frontend_epochs.add(r['frontend_sha256']);assert D(r['command'][0])==r['compiler_sha256'];source=Path(r['input_dir']);candidate=f.parent/'candidate'
  for n,h in r['inputs'].items():assert D(source/n)==h
  for n,h in r['products'].items():assert D(candidate/n)==h
  assert r['frontend_sha256']==manifest['frontend_sha256']==D(manifest['frontend']);elab=load(source/'result.json');assert elab['status']=='elaborated' and elab['returncode']==0 and elab['target']==r['target'] and elab['configs']==[r['target']]
  assert elab['command'].count('--top-module')==1;actual_top=elab['command'][elab['command'].index('--top-module')+1];assert elab.get('frontend_top_module',actual_top)==actual_top;assert actual_top== ('configmatrix.AXI4NoCFireSimHarness' if 'AXI4Test' in r['target'] else 'configmatrix.TLNoCFireSimHarness' if '.TLTest' in r['target'] else 'configmatrix.NativeNoCFireSimHarness')
  sp=directory/'sdk'/r['row_id']/'result.json';s=load(sp);assert s['returncode']==0 and s['compiler_receipt_sha256']==D(f) and s['original_bridge_constructors_retained'] and s['memory_origins_bound_to_rtl'];pins(s)
  earlier=base/'constellation-all1040-final-audit-20261122/resources'/r['row_id']
  if earlier.exists():
   resources=load(earlier);pins(resources);assert resources['verification_tool_sha256']==D(root/'automation/config_matrix/verify_blackboxes.py');assert resources['input_sha256'][str((candidate/'FireSim-generated.sv').resolve())]==D(candidate/'FireSim-generated.sv');assert resources['input_sha256'][str((source/'FireSim.fir').resolve())]==D(source/'FireSim.fir');assert resources['input_sha256'][str((source/'FireSim.anno.json').resolve())]==D(source/'FireSim.anno.json')
  else:resources=verify_blackboxes.audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate)
  assert resources['status']=='passed',resources['errors'];assert not any(n.startswith('TrafficEval') for n in resources['active_source_external_modules'])
  targets.setdefault(r['target'],set()).add(str(source));resourcepath=out/'resources'/r['row_id'];resourcepath.parent.mkdir(exist_ok=True);resourcepath.write_text(json.dumps(resources,indent=2)+'\n');rows.append({'target':r['target'],'platform':r['platform'],'row_id':r['row_id'],'native_receipt':str(f),'native_receipt_sha256':D(f),'SDK_receipt':str(sp),'SDK_receipt_sha256':D(sp),'source_resource_audit':str(resourcepath),'source_resource_audit_sha256':D(resourcepath),'input_dir':str(source),'original_harness':actual_top})
  if len(rows)%50==0:(out/'progress.json').write_text(json.dumps({'verified_rows':len(rows),'distinct_artifacts_hashed':len(cache)}));print('Independently checked',len(rows),'of1040',flush=True)
assert seen==expected and all(len(s)==1 for s in targets.values());assert len(compiler_epochs)==len(frontend_epochs)==1
terminal=base/'constellation-target-baseline-20261122/terminal-all-platforms.json';t=load(terminal);assert t['all_invocations_finished'] and t['native_returncode']==t['sdk_returncode']==0;pins(t);proofpaths.append(terminal)
representative=base/'constellation-platform-baseline-20261122/verification.json';p=load(representative);assert p['status']=='passed' and p['verified_compile_and_sdk_cells']==30
for v in p['evidence'].values():assert D(v['path'])==v['sha256']
proofpaths.append(representative)
record={'status':'passed_independent_all1040_native_SDK_source_resources_audit','verified_cells':1040,'unique_targets':104,'platforms':sorted(platforms),'compiler_epochs':sorted(compiler_epochs),'frontend_epochs':sorted(frontend_epochs),'input_sha256':{str(p):D(p) for p in proofpaths},'rows':rows,'distinct_artifacts_hashed':len(cache),'scope':'Revalidate complete per-row resource audit dependencies saved by the first audit; compute missing resource audits directly. Read the actual executed --top-module command for older source receipts lacking the optional frontend_top_module field. All104 named source-admitted standalone Constellation targets times all ten platforms, baseline options. Independently verify actual native return status, all published product and original input hashes, source harness mapping, SDK compile receipts and dependencies, retained bridge constructors, RTL memory-origin binding, active source external resource bytes, and complete unique cross product. Original source config freshness and whole-target hardware fidelity have separate representative proofs; this audit does not extend three representative module-body comparisons to all104 targets. Nine NoCEval configurations use separate source-backed adapters/audits; parameterized fragments, option axes, current compiler replays, runtime and whole goal remain incomplete.','full_matrix_complete':False};(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Independent1040 baseline audit passed',len(cache),'distinct artifacts',flush=True)

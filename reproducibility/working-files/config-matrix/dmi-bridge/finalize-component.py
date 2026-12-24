import json,hashlib,shutil
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
ROOT=Path('/scratch/jfx/fsim-circt');OUT=ROOT/'.local/config-matrix/dmi-bridge';BUILD=ROOT/'.local/goldengate-circt-tests'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def read(p):return json.loads(p.read_text())
def check(d):
 for p,h in d.items():assert sha(p)==h,p
image=read(OUT/'component/image.json');assert sha(image['path'])==image['sha256']
build=read(OUT/'component/build.json');assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved'];check(build['protected_sha256'])
changed=[f for f,h in build['source_sha256'].items() if sha(f)!=h];assert changed==[str(ROOT/'sims/firesim/sim/goldengate-circt/CMakeLists.txt')],changed
ctest=read(OUT/'portable-ctest.json');assert ctest['passed'] and ctest['sources_unchanged'] and ctest['protected_preserved'];check(ctest['source_sha256']);check(ctest['protected_sha256']);assert sha(BUILD/'goldengate-dmi-bridge-test')==image['sha256']
assert (OUT/'portable-LastTest.log').read_text().count('Test Passed.')==2
rtl=read(OUT/'rtl/verification.json');portable=read(BUILD/'dmi-bridge-source-rtl/verification.json');assert rtl['passed'] and portable['passed'] and len(rtl['runs'])==len(portable['runs'])==6
for p,h in rtl['input_sha256'].items():
 if sha(p)!=h:assert sha(OUT/'rtl/source-snapshot'/Path(p).name)==h,p
check(portable['input_sha256']);equivalent=[]
for a,b in zip(rtl['runs'],portable['runs']):
 assert a['case']==b['case'] and a['coverage']==b['coverage'];check(a['sha256']);check(b['sha256'])
 matches={name:sha(OUT/'rtl'/a['case']/name)==sha(BUILD/'dmi-bridge-source-rtl'/b['case']/name) for name in ['source.sv','native.mlir','native.sv','tb.sv']}
 assert all(matches.values());equivalent.append({'case':a['case'],'identical':matches})
assert rtl['comparison_cycles']==288000 and rtl['host_cycles']==288006
write(OUT/'portable-equivalence.json',{'passed':True,'cases':equivalent,'additional_comparison_cycles_credited':0})
shutil.copyfile(BUILD/'dmi-bridge-source-rtl/verification.json',OUT/'portable-rtl-verification.json')
ref=read(OUT/'reference/verification.json');assert ref['passed'] and ref['positive_cases']==6 and ref['register_schemas_checked']==10 and ref['expected_source_rejections']==1
sources={Path(p) for p in ctest['source_sha256']}
sources.add(ROOT/'automation/config_matrix/reference/DMIBridgeReference.scala')
sources.update((ROOT/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/DMIBridge').rglob('*'))
manifest={}
for p in sorted(sources):
 if not p.is_file():continue
 h=sha(p);dest=OUT/'source-snapshot'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);assert sha(dest)==h;manifest[str(p)]={'sha256':h,'snapshot':str(dest)}
write(OUT/'source-snapshot/manifest.json',manifest)
receipts=['component/build.json','component/image.json','component/unit.log','portable-ctest.json','portable-LastTest.log','rtl/verification.json','portable-rtl-verification.json','portable-equivalence.json','reference/compile.json','reference/runs.json','reference/verification.json','source-contract.json']
d={'passed':True,'scope':'Complete native DMI widget and shared MCRFile component, not production FireSim target compilation.','production_integration_verified':False,'full_matrix_complete':False,'image':image,'reference_cases':6,'reference_widget_instances':10,'original_register_schemas':10,'upstream_width_33_rejected':True,'portable_ctests':2,'unique_comparison_cycles':288000,'host_cycles':288006,'portable_additional_cycles_credited':0,'all_original_outputs_compared':'All output control/handshake signals; request payload when valid and AXI response payload when valid.','coverage':[{'case':x['case'],**x['coverage']} for x in rtl['runs']],'pending':['FAME token channel attachment for all instances','Native platform MMIO allocation and control routes','Native driver header generation and actual SDK validation','Actual library target replay and expanded matrix'],'source_snapshot':str(OUT/'source-snapshot/manifest.json'),'source_snapshot_sha256':sha(OUT/'source-snapshot/manifest.json'),'source_files_frozen':len(manifest),'build_source_delta':'CMake test registration changed after the successful unit build; all C++/headers are unchanged. Added Python RTL test was validated by direct and portable executions.','receipts':{p:sha(OUT/p) for p in receipts},'verified_utc':datetime.now(timezone.utc).isoformat()}
write(OUT/'component-verification.json',d)
statuspath=ROOT/'.local/config-matrix/status.json';status=read(statuspath);status['dmi_bridge_work']={'verification':str(OUT/'component-verification.json'),'verification_sha256':sha(OUT/'component-verification.json'),'scope':'Component only; real library DefaultConfig remains blocked until FAME/platform/driver integration.','production_integration_verified':False,'full_matrix_complete':False}
jobs=[]
for session,name,compiler in [(92215,'host-id-reuse-platforms-20261120','959cae03229bb0de91729fb4872cb6f983d8be6adec48de25c7df8bd90795253'),(1088,'current-frontend-cached-baseline-20261120','959cae03229bb0de91729fb4872cb6f983d8be6adec48de25c7df8bd90795253'),(44858,'current-frontend-crossbar-baseline-20261120','da0fe433fd0d30ba5530a2d6a7599125ef063d4b709f912f7886c85839e4cdde')]:
 counts=Counter(); failures=[]
 for p in (ROOT/'.local/config-matrix'/name/'rows').glob('*/result.json'):
  row=read(p);counts[row['status']]+=1
  if row['status']=='compile_failed':failures.append({'target':row['target'],'platform':row['platform'],'timeout':row.get('timeout'),'returncode':row.get('returncode'),'receipt':str(p)})
 jobs.append({'session_id':session,'root':str(ROOT/'.local/config-matrix'/name),'confirmed_live_by_handle_poll':True,'compiler_sha256':compiler,'counts':dict(counts),'failures':failures})
write(OUT/'broader-jobs-snapshot.json',{'snapshot_utc':d['verified_utc'],'jobs':jobs,'note':'Each session handle was polled live immediately before this snapshot. Keep compiler/frontend epochs separate; none are whole-matrix completion proof.'})
status['latest_status_check']={'snapshot':str(OUT/'broader-jobs-snapshot.json'),'snapshot_utc':d['verified_utc'],'full_matrix_complete':False};status['updated_utc']=d['verified_utc'];status['last_goal_turn_classification']='progress';status['goal_complete']=False;write(statuspath,status)
print(json.dumps({'dmi_component_passed':True,'comparison_cycles':d['unique_comparison_cycles'],'portable_ctests':2,'source_files_frozen':len(manifest),'production_integration_verified':False,'jobs':[{'session_id':j['session_id'],'counts':j['counts']} for j in jobs]}))

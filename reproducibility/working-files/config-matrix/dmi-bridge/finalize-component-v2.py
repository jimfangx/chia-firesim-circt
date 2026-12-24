import json,hashlib,shutil
from pathlib import Path
from datetime import datetime,timezone
R=Path('/scratch/jfx/fsim-circt');P=R/'.local/config-matrix/dmi-bridge';B=R/'.local/goldengate-circt-tests'
def read(p):return json.loads(p.read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def check(d):
 for p,h in d.items():assert sha(p)==h,p
image=read(P/'component-v2/image.json');assert sha(image['path'])==image['sha256']
build=read(P/'component-v2/build.json');assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved'];check(build['source_sha256']);check(build['protected_sha256'])
unit=read(P/'zero-v2/ctest.json');assert unit['returncode']==0
ctest=read(P/'portable-v2/portable-ctest.json');assert ctest['passed'] and ctest['sources_unchanged'] and ctest['protected_preserved'];check(ctest['source_sha256']);check(ctest['protected_sha256'])
assert (P/'portable-v2/portable-LastTest.log').read_text().count('Test Passed.')==2
old=read(P/'rtl/verification.json');identity=read(P/'component-v2/prior-geometry-identity.json');zero=read(P/'zero-v2/rtl/verification.json');portable=read(B/'dmi-bridge-source-rtl/verification.json')
assert old['passed'] and identity['passed'] and zero['passed'] and portable['passed'];assert len(identity['cases'])==6 and len(portable['runs'])==7
for case in identity['cases']:check(case['sha256']);assert all(case['identical'].values())
check(zero['input_sha256']);check(portable['input_sha256'])
portable_by={x['case']:x for x in portable['runs']};equivalence=[]
for directory,runs in [(P/'rtl',old['runs']),(P/'zero-v2/rtl',zero['runs'])]:
 for case in runs:
  check(case['sha256']);other=portable_by[case['case']];check(other['sha256']);assert case['coverage']==other['coverage']
  identical={name:sha(directory/case['case']/name)==sha(B/'dmi-bridge-source-rtl'/case['case']/name) for name in ['source.sv','native.mlir','native.sv','tb.sv']};assert all(identical.values());equivalence.append({'case':case['case'],'identical':identical})
assert portable['comparison_cycles']==old['comparison_cycles']+zero['comparison_cycles']==336000
assert read(P/'zero-v2/old-native-rejection.json')['expected_failure_reproduced']
contract=read(P/'source-contract.json');contract['zero_width_support_native_verification_pending']=False;contract['zero_width_native_verification']=str(P/'zero-v2/rtl/verification.json');write(P/'source-contract-v2.json',contract)
write(P/'portable-v2/equivalence.json',{'passed':True,'cases':equivalence,'additional_comparison_cycles_credited':0})
shutil.copyfile(B/'dmi-bridge-source-rtl/verification.json',P/'portable-v2/rtl-verification.json')
source_files={Path(p) for p in ctest['source_sha256']};source_files.add(R/'automation/config_matrix/reference/DMIBridgeReference.scala');source_files.update((R/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/DMIBridge').rglob('*'));manifest={}
for p in sorted(source_files):
 if not p.is_file():continue
 h=sha(p);dest=P/'source-snapshot-v2'/p.relative_to(R);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);assert sha(dest)==h;manifest[str(p)]={'sha256':h,'snapshot':str(dest)}
write(P/'source-snapshot-v2/manifest.json',manifest)
receipts=['component-v2/build.json','component-v2/image.json','component-v2/unit.log','component-v2/prior-geometry-identity.json','zero-width-audit/verification.json','reference-zero/runs.json','zero-v2/old-native-rejection.json','zero-v2/rtl/verification.json','zero-v2/ctest.json','portable-v2/portable-ctest.json','portable-v2/portable-LastTest.log','portable-v2/rtl-verification.json','portable-v2/equivalence.json','source-contract-v2.json']
record={'passed':True,'scope':'Native DMI widget and shared MCRFile component; source-supported zero-bit address included. Production FAME/platform/driver integration remains pending.','production_integration_verified':False,'full_matrix_complete':False,'image':image,'source_supported_address_range':[0,32],'verified_address_widths':[0,1,7,12,32],'verified_instance_counts':[1,2,4],'original_width_33_rejected':True,'rtl_reference_cases':7,'original_widget_instances':11,'comparison_cycles':336000,'host_cycles':336007,'portable_additional_comparison_cycles_credited':0,'ctests':2,'prior_six_geometries_native_ir_and_sv_byte_identical':True,'prior_simulation_receipt':str(P/'rtl/verification.json'),'prior_simulation_receipt_sha256':sha(P/'rtl/verification.json'),'v1_source_contract_archive':str(P/'component/source-contract-v1.json'),'source_snapshot':str(P/'source-snapshot-v2/manifest.json'),'source_snapshot_sha256':sha(P/'source-snapshot-v2/manifest.json'),'receipts':{p:sha(P/p) for p in receipts},'pending':['FAME attachment including all five channels and per-instance token gates','Platform MMIO allocation and routing','Driver-header generation and actual SDK checks','Actual library target replays and expanded matrix'],'verified_utc':datetime.now(timezone.utc).isoformat()}
write(P/'component-v2-verification.json',record)
status_path=R/'.local/config-matrix/status.json';status=read(status_path);status['dmi_bridge_work']={'verification':str(P/'component-v2-verification.json'),'verification_sha256':sha(P/'component-v2-verification.json'),'scope':record['scope'],'production_integration_verified':False,'full_matrix_complete':False};status['next_observed_gap']['verified_component']=str(P/'component-v2-verification.json');status['next_observed_gap']['remaining']='Attach verified DMI widget to actual FAME channels, platform control routes and driver generation; then replay original Rocket library configs.';status['updated_utc']=record['verified_utc'];status['last_goal_turn_classification']='progress';status['goal_complete']=False;write(status_path,status)
print(json.dumps({k:record[k] for k in ['passed','rtl_reference_cases','comparison_cycles','ctests','production_integration_verified','full_matrix_complete']}))

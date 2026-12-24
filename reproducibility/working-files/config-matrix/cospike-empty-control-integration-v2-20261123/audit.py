from pathlib import Path
import json,hashlib
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
 return h.hexdigest()
primitivepath=base/'cospike-empty-control-native-20261123/component-verification.json';primitive=load(primitivepath)
assert primitive['total_differential_RTL_cycles']==128000 and primitive['source_registers']==0 and primitive['source_region_bytes']==2
retained=load(out/'retained-binary-inputs.json');historical=primitive['exact_source_and_test_binary_snapshots'];verified={};historical_resolutions=[]
def check(p,h):
 p=Path(p);resolved=p
 if not p.is_file() or D(p)!=h:
  version=retained.get(str(p))
  if version and version['sha256']==h:resolved=Path(version['retained'])
  else:
   version=historical.get(str(p));assert version and version['sha256']==h,('unresolved exact historical version',str(p),h)
   resolved=Path(version['archive'])
  historical_resolutions.append(dict(original=str(p),sha256=h,retained=str(resolved)))
 assert D(resolved)==h,(str(resolved),h)
 verified[(str(p),h)]=str(resolved)
def proof(p):
 d=load(p);check(p,D(p))
 for n,h in d.get('input_sha256',{}).items():check(n,h)
 return d
check(__file__,D(__file__))
docs=proof(out/'documentation-update.json');assert docs['execution_sources_changed'] is False
for n,version in docs['files'].items():check(n,version['after_sha256'])
compiler=load(out/'compiler.json');check(compiler['path'],compiler['sha256']);check(compiler['source_build_receipt'],compiler['source_build_receipt_sha256'])
build=load(compiler['source_build_receipt']);assert build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved']
for n,h in build['source_sha256'].items():check(out/'source-after'/n,h)
for n,h in build['protected_sha256'].items():check(n,h)
proof(primitivepath)
focused=proof(out/'focused-v1.json');assert focused['returncode']==0
probe=proof(out/'probe-verification.json');assert probe['returncode']==0 and probe['actual_SDK_compilations']==2
component=load(out/'probe-result.json');assert component['passed'] and component['positive_complete_Vitis_components']==2 and component['atomic_negative_cases']==20
for n,h in probe['production_objects_sha256'].items():check(n,h)
fidelity=proof(base/'cospike-current-frontend-20261123/fidelity-verification.json');assert fidelity['status']=='passed_current99140_complete_original_Cospike_hardware_and_annotations_with_explicit_diagnostic_relocations'
for platform in ['f2','vitis']:
 d=proof(out/platform/'verification.json');assert d['platform']==platform and d['target']=='firechip.chip.FireSimLargeBoomCospikeConfig'
 assert d['native_returncode']==d['SDK_returncode']==d['RTL_returncode']==0 and d['status'].startswith('passed_')
 assert d['original_channels']==29 and d['original_widths']['retireWidth']==3
 annotations=load(d['command'][d['command'].index('--annotation-file')+1]);bridges=[a for a in annotations if a.get('widgetClass')=='firechip.goldengateimplementations.CospikeBridgeModule'];assert len(bridges)==1 and bridges[0]['widgetConstructorKey']['cfg']['mem0_size']==1<<34
whole=proof(out/'whole-verification.json');assert whole['status']=='passed_four_complete_native_comparisons_resources_SDK_and_full_RTL_consumers' and len(whole['cases'])==4
for case in whole['cases']:assert case['native_returncode']==0 and not case['unexpected_published_product_changes']
record=dict(status='passed_independent_original_Cospike_empty_control_source_RTL_CPU_Vitis_full_targets_and_four_nonCospike_regressions',compiler_sha256=compiler['sha256'],verified_artifact_versions=len(verified),input_versions=[dict(path=p,sha256=h,resolved=r) for (p,h),r in sorted(verified.items())],historical_resolutions=historical_resolutions,source_differential_cycles=128000,source_registers=0,source_region_bytes=2,platforms=['f2','vitis'],scope='Original complete one-core large BOOM Cospike retireWidth3/29channels/16GiB input, unchanged target and full fresh-source fidelity proof; actual F2 and Vitis native+realSDK+resources+full synthesisFPGATop RTL consumers. Exact empty control source transport, allocated two-byte zero-register endpoints and real request/response routing integrated into production. One/two CPU bridge fixtures with17 atomic negatives; real Print/Cospike and Cospike/Print/Cospike FPGA compositions with20 negatives and2 SDK compilations. Four complete ordinary target products retain exact byte identity except verified resource-directory relocation, including SDK/resources/fullRTL. Other platforms/options/runtime/FPGA/full matrix remain separate.',full_matrix_complete=False)
assert not (out/'qualified-verification.json').exists();(out/'qualified-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(verified),flush=True)

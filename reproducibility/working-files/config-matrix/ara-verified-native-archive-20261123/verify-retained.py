from pathlib import Path
import hashlib,json,shutil
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
parent=base/'ara-current-F2-native-SDK-resource-audit-20261123/verification.json';proof=json.loads(parent.read_text());archive=out/'verification.json'
assert proof['status']=='passed_independent_all_four_original_Ara_F2_native_SDK_resource_and_source_fidelity_audit'
assert json.loads(archive.read_text())['status'].startswith('passed_verified_four_Ara')
pins={};resolved=[]
for name,h in proof['input_sha256'].items():
 f=Path(name)
 if D(f)!=h:
  rel=f.relative_to(root/'sims/firesim/sim/goldengate-circt');original=base/'ara-original-resource-native-support-20261123/source-after'/rel
  assert D(original)==h,('exact recorded source missing',name,h)
  saved=out/'recorded-source-snapshots'/rel;saved.parent.mkdir(parents=True,exist_ok=True)
  if not saved.exists():shutil.copyfile(original,saved)
  assert D(saved)==h;resolved.append(dict(original=name,archive=str(saved),sha256=h));f=saved
 pins[str(f)]=h
assert len(pins)==len(proof['input_sha256'])==2532
result=dict(status='passed_all2532_original_Ara_native_SDK_resource_coverage_pins_after_verified_archival',parent=str(parent),parent_sha256=D(parent),archive_verification=str(archive),archive_verification_sha256=D(archive),producer_sha256=D(__file__),historical_source_versions=resolved,input_sha256=pins,verified_artifacts=len(pins),scope='All2532 original sealed native/SDK/resource audit pins verified, with every changed historical source version resolved through exact e99 build source snapshots. Source epochs are never relabeled current. Only unpublished unpinned intermediates archived; actual full RTL consumers remain separate/live, and remaining platform/options/final compiler replay are pending.',full_matrix_complete=False)
(out/'retained-coverage-verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result['status'],len(resolved),'exact historical source versions',flush=True)

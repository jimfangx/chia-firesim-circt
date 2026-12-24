from pathlib import Path
import hashlib,json,tarfile
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def sd(f):
 h=hashlib.sha256()
 for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def digest(p):
 with Path(p).open('rb') as f:return sd(f)
proofpath=base/'ara-current-F2-native-SDK-resource-audit-20261123/verification.json';proof=load(proofpath)
assert proof['status']=='passed_independent_all_four_original_Ara_F2_native_SDK_resource_and_source_fidelity_audit'
assert len(proof['rows'])==4
source=root/'sims/firesim/sim/goldengate-circt'
historical={};retained={}
for p,h in proof['input_sha256'].items():
 if digest(p)==h:retained[p]=h
 else:
  assert Path(p).is_relative_to(source) and Path(p).suffix in ['.cpp','.h','.txt']
  historical[p]=dict(recorded_epoch_sha256=h,current_sha256=digest(p))
# Historical source pins are explicitly reported, never rewritten or counted as
# current-source passes. The frozen compiler and all 2526+ runtime/proof artifacts
# still match. Archive only unpinned phase dumps from four terminal successful rows.
protected={Path(p).resolve() for p in proof['input_sha256']};plans=[]
for entry in proof['rows']:
 rowpath=base/'ara-original-resource-F2-baselines-20261123/rows'/entry['row_id']/'result.json';row=load(rowpath)
 assert digest(rowpath)==entry['native_receipt_sha256'] and row['status']=='compiled' and row['returncode']==0 and not row['timeout']
 c=rowpath.parent/'candidate'
 protected|={(c/n).resolve() for n in row['products']}
 protected|={(c/n).resolve() for n in ['post-debug-synthesis-all.json','post-host-clock-wiring-all.json','post-bridge-extraction-all.json']}
 files=[f for f in c.iterdir() if f.is_file() and not f.is_symlink() and f.resolve() not in protected and f.name.startswith('post-') and f.suffix in ['.mlir','.fir','.json']]
 assert files
 archive=rowpath.parent/'unpublished-intermediates.tar.gz';assert not archive.exists()
 plans.append((files,archive,dict(row=str(rowpath),archive=str(archive),members={f.name:digest(f) for f in files},original_bytes=sum(f.stat().st_size for f in files))))
record=dict(status='archiving_completed_Ara_native_SDK_resource_rows_only',parent=str(proofpath),parent_sha256=digest(proofpath),retained_artifact_count=len(retained),historical_source_pins=historical,rows=[p[2] for p in plans],producer_sha256=digest(__file__),scope='Four original Ara F2 rows passed native/SDK/resources audit. Full RTL consumers still running and are not claimed passed. Only unpinned unpublished dumps archived; native products and debug/final-clock/bridge metadata retained. Existing historical source pins are reported as historical, never rewritten or asserted current. No new matrix coverage.',full_matrix_complete=False)
p=out/'verification.json';assert not p.exists()
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
for files,archive,row in plans:
 with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
  for f in files:tar.add(f,arcname=f.name,recursive=False)
 with tarfile.open(archive,'r:gz') as tar:
  members=tar.getmembers();assert len(members)==len(files) and {m.name for m in members}==set(row['members']) and all(m.isfile() for m in members)
  for member in members:assert sd(tar.extractfile(member))==row['members'][member.name]
 row.update(status='verified_archive_before_removing_originals',archive_bytes=archive.stat().st_size,archive_sha256=digest(archive));save()
 for f in files:
  assert f.resolve() not in protected and digest(f)==row['members'][f.name];f.unlink()
 row.update(status='passed_verified_unpublished_archive',reclaimed_bytes=row['original_bytes']-row['archive_bytes']);save();print(row['row'],row['reclaimed_bytes'],flush=True)
assert all(digest(p)==h for p,h in retained.items())
record.update(status='passed_verified_four_Ara_native_SDK_resource_archives_retained_all_unchanged_coverage_pins',reclaimed_bytes=sum(r['reclaimed_bytes'] for r in record['rows']));save();print(record['status'],round(record['reclaimed_bytes']/2**30,3),'GiB',flush=True)

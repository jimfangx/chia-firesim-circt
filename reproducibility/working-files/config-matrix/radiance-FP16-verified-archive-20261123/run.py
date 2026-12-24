from pathlib import Path
import hashlib,json,tarfile
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def stream_digest(stream):
 h=hashlib.sha256()
 for b in iter(lambda:stream.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def digest(p):
 with Path(p).open('rb') as f:return stream_digest(f)
proofpath=base/'radiance-FP16-current-F2-final-audit-20261123/verification.json';proof=load(proofpath)
assert proof['status']=='passed_independent_original_e99_FP16_Radiance_F2_native_fidelity_SDK_resources_and_full_RTL_audit'
assert proof['verified_artifacts']==281
assert all(digest(p)==h for p,h in proof['input_sha256'].items())
rowpath=Path(proof['native_receipt']);row=load(rowpath);assert row['status']=='compiled' and row['returncode']==0 and not row['timeout']
candidate=rowpath.parent/'candidate';protected={Path(p).resolve() for p in proof['input_sha256']}
protected|={(candidate/n).resolve() for n in row['products']}
protected|={(candidate/n).resolve() for n in ['post-debug-synthesis-all.json','post-host-clock-wiring-all.json','post-bridge-extraction-all.json']}
files=[p for p in candidate.iterdir() if p.is_file() and not p.is_symlink() and p.resolve() not in protected and p.name.startswith('post-') and p.suffix in ['.fir','.mlir','.json']]
assert files
archive=rowpath.parent/'unpublished-intermediates.tar.gz';assert not archive.exists()
record=dict(status='archiving_only_completed_original_FP16_unpublished_intermediates',parent=str(proofpath),parent_sha256=digest(proofpath),original_coverage_pins=281,archive=str(archive),members={p.name:digest(p) for p in files},original_bytes=sum(p.stat().st_size for p in files),producer_sha256=digest(__file__),scope='Actual original FP16 F2 baseline already passed independent native/fidelity/SDK/resources/fullRTL audit. Member-by-member verified archival of unpublished phase dumps only, preserving all281 sealed inputs plus all native products and debug/final-clock/bridge metadata. No new native cells or broader compiler/platform/options/runtime/FPGA pass.',full_matrix_complete=False)
p=out/'verification.json';assert not p.exists()
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
 for f in files:tar.add(f,arcname=f.name,recursive=False)
with tarfile.open(archive,'r:gz') as tar:
 members=tar.getmembers();assert len(members)==len(files) and {m.name for m in members}==set(record['members']) and all(m.isfile() for m in members)
 for member in members:assert stream_digest(tar.extractfile(member))==record['members'][member.name]
record.update(status='archive_members_verified_before_removing_unpublished_copies',archive_bytes=archive.stat().st_size,archive_sha256=digest(archive));save()
for f in files:
 assert f.resolve() not in protected and digest(f)==record['members'][f.name]
 f.unlink()
assert all(digest(p)==h for p,h in proof['input_sha256'].items())
record.update(status='passed_verified_FP16_unpublished_archive_and_retained_complete_F2_coverage',reclaimed_bytes=record['original_bytes']-record['archive_bytes']);save();print(record['status'],round(record['reclaimed_bytes']/1024**3,3),'GiB reclaimed',flush=True)

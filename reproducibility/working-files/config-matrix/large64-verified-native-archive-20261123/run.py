from pathlib import Path
import json,hashlib,tarfile
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def sd(f):
 h=hashlib.sha256()
 for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def D(p):
 with Path(p).open('rb') as f:return sd(f)
parent=base/'cloned-v4-index-native-20261122/native-results.json';source=load(parent);row=next(r for r in source['cases'] if r['name']=='f2')
assert row['status']=='compiled' and row['returncode']==row['sdk_returncode']==0 and row['original_bridge_constructors_retained'] and row['resource_audit']['status']=='passed'
snapshot=out/'native-results-before-archive.json';assert not snapshot.exists();snapshot.write_bytes(parent.read_bytes());assert next(r for r in load(snapshot)['cases'] if r['name']=='f2')==row
candidate=base/'cloned-v4-index-native-20261122/native-f2';compiler=Path(row['command'][0]);assert compiler.is_file()
pins={str(snapshot):D(snapshot),str(compiler):D(compiler),str(Path(__file__)):D(__file__)}
for n,h in row['products'].items():assert D(candidate/n)==h;pins[str(candidate/n)]=h
for n,h in row['sdk_input_sha256'].items():assert D(n)==h;pins[n]=h
protected={Path(n).resolve() for n in pins}
protected|={(candidate/n).resolve() for n in ['post-debug-synthesis-all.json','post-host-clock-wiring-all.json','post-bridge-extraction-all.json']}
files=sorted([f for f in candidate.iterdir() if f.is_file() and not f.is_symlink() and f.name.startswith('post-') and f.suffix in ['.fir','.mlir','.json'] and f.resolve() not in protected])
assert len(files)>1000
record=dict(status='archiving_only_terminal_verified_a9_original64core_F2_unpublished_intermediates',input_sha256=pins,parent_live_index=str(parent),historical_parent_sha256=D(snapshot),original_F2_row=row,batches=[],planned_files=len(files),planned_bytes=sum(f.stat().st_size for f in files),scope='Only completed original64core MegaBOOMV4 a9F2 row with actual native return0, realSDK0, resources passed and original constructors retained. Old parent is still running its separate Vitis row; leave that live process, output and mutable index untouched. Preserve every13publishedproduct and all SDK inputs plus source/debug/finalclock annotations. Member-verified archival of unpinned phase dumps only, in bounded batches to reclaim real disk space. No latest compiler/fullRTL/runtime/FPGA/new matrix claim.',full_matrix_complete=False)
p=out/'verification.json';assert not p.exists()
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
for start in range(0,len(files),250):
 batch=files[start:start+250];archive=candidate/('unpublished-intermediates-'+str(start//250).zfill(3)+'.tar.gz');assert not archive.exists()
 item=dict(archive=str(archive),members={f.name:D(f) for f in batch},original_bytes=sum(f.stat().st_size for f in batch),status='archiving');record['batches'].append(item);save()
 with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
  for f in batch:tar.add(f,arcname=f.name,recursive=False)
 with tarfile.open(archive,'r:gz') as tar:
  members=tar.getmembers();assert len(members)==len(batch) and {m.name for m in members}==set(item['members']) and all(m.isfile() for m in members)
  for member in members:assert sd(tar.extractfile(member))==item['members'][member.name]
 item.update(status='archive_member_hashes_verified_before_removal',archive_bytes=archive.stat().st_size,archive_sha256=D(archive));save()
 for f in batch:assert f.resolve() not in protected and D(f)==item['members'][f.name];f.unlink()
 assert next(r for r in load(parent)['cases'] if r['name']=='f2')==row
 item.update(status='passed_verified_unpublished_archive_batch',reclaimed_bytes=item['original_bytes']-item['archive_bytes']);save();print(start//250,item['reclaimed_bytes'],'bytes reclaimed',flush=True)
assert all(D(p)==h for p,h in pins.items())
record.update(status='passed_verified_a9_original64core_F2_archival_and_all_native_SDK_resource_pins_retained',reclaimed_bytes=sum(b['reclaimed_bytes'] for b in record['batches']));save();print(record['status'],round(record['reclaimed_bytes']/2**30,3),'GiB',flush=True)

from pathlib import Path
import json,hashlib,tarfile,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());record={'status':'running','rows':[],'scope':'Archive only unpublished intermediate post-* FIRRTL/MLIR/annotation dumps from finished Constellation baseline rows. Preserve every published native product, resource, input, SDK dependency, original result receipt and debug activation snapshot. Verify every tar member against original SHA256 before removing the redundant uncompressed intermediate. Archives and exact member hashes remain reviewable. No new compiler/SDK/RTL pass inferred.','full_matrix_complete':False}
def save():(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for dirname,count in [('constellation-target-baseline-20261122',1010),('constellation-platform-baseline-20261122',30)]:
 directory=base/dirname;s=load(directory/'summary.json');v=load(directory/'sdk/verification.json');assert s['selection_complete'] and s['counts']=={'compiled':count} and v['status']=='passed' and v['verified_rows']==count;inputs={str(p):D(p) for p in [directory/'summary.json',directory/'sdk/verification.json']}
 for f in sorted(directory.glob('rows/*/result.json')):
  row=load(f);assert row['status']=='compiled';sdk=directory/'sdk'/row['row_id']/'result.json';sr=load(sdk);assert sr['returncode']==0 and sr['compiler_receipt_sha256']==D(f);candidate=f.parent/'candidate';keep=set(row['products'])|{'post-debug-synthesis-all.json'};dependencies={Path(p).resolve() for p in sr['input_sha256']};files=[p for p in candidate.iterdir() if p.is_file() and p.name not in keep and p.resolve() not in dependencies and p.name.startswith('post-') and (p.suffix in ['.fir','.mlir'] or p.name.endswith('-all.json'))]
  if not files:continue
  archive=f.parent/'unpublished-intermediates.tar.gz';assert not archive.exists();hashes={p.name:D(p) for p in files};original_bytes=sum(p.stat().st_size for p in files)
  with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
   for p in files:tar.add(p,arcname=p.name,recursive=False)
  with tarfile.open(archive,'r:gz') as tar:
   assert {m.name for m in tar.getmembers()}==set(hashes)
   for n,h in hashes.items():assert hashlib.sha256(tar.extractfile(n).read()).hexdigest()==h
  assert all(D(p)==hashes[p.name] for p in files);proof={'status':'archived_verified_unpublished_intermediates','native_receipt_sha256':D(f),'SDK_receipt_sha256':D(sdk),'archive_sha256':D(archive),'members':hashes,'original_bytes':original_bytes,'archive_bytes':archive.stat().st_size,'all_native_products_and_SDK_dependencies_retained':True};proofpath=f.parent/'unpublished-archive.json';proofpath.write_text(json.dumps(proof,indent=2)+'\n')
  for p in files:assert D(p)==hashes[p.name];p.unlink()
  assert D(f)==proof['native_receipt_sha256'] and D(sdk)==proof['SDK_receipt_sha256'];record['rows'].append({'row_id':row['row_id'],'proof':str(proofpath),'proof_sha256':D(proofpath),'original_bytes':original_bytes,'archive_bytes':archive.stat().st_size});save()
  if len(record['rows'])%50==0:print('Unpublished Constellation intermediates archived and verified',len(record['rows']),flush=True)
 assert all(D(p)==h for p,h in inputs.items())
record.update(status='passed_verified_unpublished_archive',all_invocations_finished=True,total_original_bytes=sum(r['original_bytes'] for r in record['rows']),total_archive_bytes=sum(r['archive_bytes'] for r in record['rows']));save();print('Completed verified unpublished archival',len(record['rows']),'rows',flush=True)

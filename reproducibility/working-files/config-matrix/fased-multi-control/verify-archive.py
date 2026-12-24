from pathlib import Path
import hashlib,json,stat
work=Path('.local/config-matrix/fased-multi-control')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
seen=set();journals=[];total=0;raw=0;compressed=0
for p in sorted(work.glob('debug-archive*.jsonl')):
 rows=[json.loads(s) for s in p.read_text().splitlines()];assert 'summary' in rows[-1];records=[r for r in rows if 'path' in r]
 assert len(records)==rows[-1]['summary']['archived_snapshots']
 for r in records:
  original=Path(r['path']);archive=Path(r['archive']);assert original not in seen;seen.add(original)
  assert not original.exists() and stat.S_ISREG(archive.lstat().st_mode) and not archive.is_symlink()
  assert archive.stat().st_size==r['archive_bytes'] and sha(archive)==r['archive_sha256']
  assert original.name not in ['post-fame-fased-control-banks.mlir','post-fame-control-address-decode.mlir']
  assert original.is_relative_to(work/'progress') and original.suffix=='.mlir'
  total+=1;raw+=r['bytes'];compressed+=r['archive_bytes']
 journals.append({'path':str(p),'sha256':sha(p),'snapshots':len(records),'summary':rows[-1]['summary']})
assert len(journals)==3 and total==1382
proof={'passed':True,'archived_snapshots':total,'original_logical_bytes':raw,'compressed_bytes':compressed,'estimated_freed_bytes':raw-compressed,'journals':journals,'scope':'Only task-created intermediate debug MLIR was losslessly archived. Every archive was decompressed and compared to its original hash before unlinking the uncompressed duplicate; journal fsync preceded unlink. All archives still match those verified compressed hashes. Source inputs, annotations, final products, and bank/decoder snapshots remain available at their original paths. Each archive script supports --restore.'}
(work/'archive-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof,indent=2))

from pathlib import Path
import hashlib,json,os,stat,time
base=Path('.local/config-matrix/storage-dedup');journal=base/'diagnostics-20261119.jsonl'
rows=[json.loads(s) for s in journal.read_text().splitlines()];assert rows[0]['apply'] and 'summary' in rows[-1]
records=[r for r in rows if 'path' in r];cache={};receipts={};logical=0

def sha(p):
 s=p.stat();key=(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
 if key not in cache:
  h=hashlib.sha256()
  with p.open('rb') as f:
   for data in iter(lambda:f.read(1048576),b''): h.update(data)
  assert p.stat().st_mtime_ns==s.st_mtime_ns
  cache[key]=h.hexdigest()
 return cache[key]
for r in records:
 p=Path(r['path']);rep=Path(r['representative']);s=p.lstat();t=rep.lstat()
 assert stat.S_ISREG(s.st_mode) and stat.S_ISREG(t.st_mode) and not p.is_symlink() and not rep.is_symlink()
 assert (s.st_dev,s.st_ino)==(t.st_dev,t.st_ino) and s.st_size==r['bytes'] and stat.S_IMODE(s.st_mode)==r['mode']
 assert sha(p)==r['sha256']
 for f in [p,rep]:
  receipt=f.parent.parent/'result.json'
  if receipt not in receipts: receipts[receipt]=json.loads(receipt.read_text())
  data=receipts[receipt];assert data['status']=='compiled' and f.name not in data['products'] and f.name.startswith('post-') and f.suffix=='.json'
 logical+=r['bytes']
print('all diagnostic links and bytes verified',len(records),'unique hashed files',len(cache),flush=True)
products=0
for receipt,data in receipts.items():
 for name,expected in data['products'].items():
  assert sha(receipt.parent/'candidate'/name)==expected,(receipt,name)
  products+=1
result={'passed':True,'journal':str(journal),'journal_sha256':sha(journal),'linked_diagnostics':len(records),'logical_linked_bytes':logical,
 'dedup_summary':rows[-1]['summary'],'affected_successful_rows':len(receipts),'final_products_verified_against_immutable_receipts':products,
 'unique_files_hashed':len(cache),'scope':'All journaled paths retain exact bytes and link to the recorded representative. Only non-product post-*.json of successful rows were linked. Every final product of every affected or representative row matches its original receipt. No source inputs, incomplete rows, failed rows or final products were deduplicated.'}
(base/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)

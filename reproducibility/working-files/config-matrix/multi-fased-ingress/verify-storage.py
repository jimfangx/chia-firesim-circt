from pathlib import Path
import collections,hashlib,json,os
root=Path.cwd();journal=root/'.local/config-matrix/.storage-dedup/diagnostics-20261119-multi-fased-ingress.jsonl'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
lines=[json.loads(s) for s in journal.read_text().splitlines()];rows=[x for x in lines if 'path' in x];seen=set();products={};refs=set()
for r in rows:
 p=Path(r['path']);q=Path(r['representative']);a=p.stat();b=q.stat();assert (a.st_dev,a.st_ino)==(b.st_dev,b.st_ino)
 key=(a.st_dev,a.st_ino)
 if key not in seen:assert sha(p)==r['sha256'];seen.add(key)
 receipt=p.parent.parent/'result.json';refs.add(receipt)
for receipt in refs:
 d=json.loads(receipt.read_text());assert d['status']=='compiled'
 for n,h in d['products'].items():assert sha(receipt.parent/'candidate'/n)==h;products[str(receipt.parent/'candidate'/n)]=h
record={'passed':True,'journal':str(journal),'journal_sha256':sha(journal),'linked_diagnostics':len(rows),'unique_linked_contents_verified':len(seen),'affected_compiled_rows':len(refs),'final_products_verified':len(products),'summary':lines[-1]['summary']}
(root/'.local/config-matrix/multi-fased-ingress/storage-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))

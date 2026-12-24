from pathlib import Path
import gzip,hashlib,json
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-ingress';journal=root/'.local/config-matrix/.storage-dedup/diagnostic-archives-20261119-multi-fased-ingress.jsonl'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
lines=[json.loads(s) for s in journal.read_text().splitlines()];records=[r for r in lines if 'path' in r];assert 'summary' in lines[-1];seen={};receipts=set();products={}
for r in records:
 p=Path(r['path']);z=Path(r['archive']);assert not p.exists() and z.is_file();key=(z.stat().st_dev,z.stat().st_ino)
 if key not in seen:
  assert sha(z)==r['archive_sha256'];h=hashlib.sha256()
  with gzip.open(z,'rb') as f:
   for b in iter(lambda:f.read(1048576),b''):h.update(b)
  assert h.hexdigest()==r['sha256'];seen[key]=r['group']
 assert seen[key]==r['group'];receipt=p.parent.parent/'result.json';d=json.loads(receipt.read_text());assert d['status']=='compiled' and p.name not in d['products'];receipts.add(receipt)
for p in receipts:
 d=json.loads(p.read_text())
 for n,h in d['products'].items():assert sha(p.parent/'candidate'/n)==h;products[str(p.parent/'candidate'/n)]=h
roundtrip=json.loads((w/'storage-archive-roundtrip.json').read_text());assert roundtrip['passed']
record={'passed':True,'journal':str(journal),'journal_sha256':sha(journal),'archived_diagnostic_paths':len(records),'unique_compressed_groups_verified':len(seen),'affected_compiled_rows':len(receipts),'final_products_verified':len(products),'summary':lines[-1]['summary'],'roundtrip_verification':str(w/'storage-archive-roundtrip.json'),'tool_sha256':sha(root/'automation/config_matrix/archive_diagnostics.py'),'restoration':'python3 automation/config_matrix/archive_diagnostics.py --restore --journal '+str(journal)}
(w/'storage-archive-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))

from pathlib import Path
import concurrent.futures,hashlib,json,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-host';journal=root/'.local/config-matrix/.storage-dedup/fir-archives-20261119-multi-fased-host.jsonl'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
while True:
 if not journal.exists():time.sleep(2);continue
 lines=journal.read_text().splitlines()
 if lines and 'summary' in json.loads(lines[-1]):break
 time.sleep(2)
records=[json.loads(line) for line in lines];summary=records[-1]['summary'];rows=[r for r in records if 'path' in r];groups={};receipts={}
for r in rows:
 p=Path(r['path']);z=Path(r['archive']);assert not p.exists() and z.is_file();info=z.stat();key=(info.st_dev,info.st_ino)
 if key in groups:assert groups[key]['group']==r['group'] and groups[key]['archive_sha256']==r['archive_sha256']
 else:groups[key]=r
 receipt=p.parent.parent/'result.json'
 if receipt not in receipts:receipts[receipt]=json.loads(receipt.read_text())
 d=receipts[receipt];assert d['status']=='compiled' and p.name not in d['products']
def verify_group(r):assert sha(Path(r['archive']))==r['archive_sha256'];return 1
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:assert sum(pool.map(verify_group,groups.values()))==len(groups)
products={}
for receipt,d in receipts.items():
 for n,h in d['products'].items():products[receipt.parent/'candidate'/n]=h
def verify_product(pair):p,h=pair;assert sha(p)==h;return 1
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:assert sum(pool.map(verify_product,products.items()))==len(products)
previous=json.loads((root/'.local/config-matrix/multi-fased-mmio/fir-archive-roundtrip.json').read_text());tool=root/'automation/config_matrix/archive_fir_diagnostics.py';assert sha(root/'automation/config_matrix/archive_diagnostics.py')==previous['shared_tool_sha256'];assert previous['passed'] and previous['metadata_restoration_verified'] and sha(tool)==previous['tool_sha256']
record={'passed':True,'journal':str(journal),'journal_sha256':sha(journal),'archived_diagnostic_paths':len(rows),'unique_compressed_groups_verified':len(groups),'affected_compiled_rows':len(receipts),'final_products_verified':len(products),'summary':summary,'content_verification_scope':'The archiver independently hashes and decompresses each group before unlinking originals. This audit verifies every resulting compressed group hash and hardlink identity against that journal, excludes final products, and independently checks every affected final product hash.','tool_sha256':sha(tool),'previous_unchanged_restore_tool_roundtrip':str(root/'.local/config-matrix/multi-fased-mmio/fir-archive-roundtrip.json'),'restoration':'python3 automation/config_matrix/archive_fir_diagnostics.py --restore --journal '+str(journal)}
(w/'fir-archive-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))

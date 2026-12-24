from pathlib import Path
import hashlib,json,sys
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-headers';folder=work/'validated'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
import time
while len(list((folder/'regressions').glob('*/result.json')))<12:time.sleep(2)
rows=[];identical=0;relocated=0;compiler=json.loads((work/'compiler.json').read_text());assert sha(compiler['path'])==compiler['sha256']
for receipt in sorted((folder/'regressions').glob('*/result.json')):
 d=json.loads(receipt.read_text());assert d['returncode']==0 and d['compiler_sha256']==compiler['sha256'];ref=Path(d['reference_receipt']);assert sha(ref)==d['reference_receipt_sha256'];before=json.loads(ref.read_text());assert before['inputs']==d['inputs']
 source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256'];assert json.loads(source.read_text())['products']==d['inputs']
 for n,h in d['inputs'].items():assert sha(source.parent/n)==h
 assert d['products'].keys()==before['products'].keys()
 for n,h in d['products'].items():
  p=receipt.parent/'candidate'/n;q=ref.parent/'candidate'/n;assert sha(p)==h and sha(q)==before['products'][n]
  if h==before['products'][n]:identical+=1;continue
  assert n=='firrtl_black_box_resource_files.f',(d['name'],n)
  def contents(p):return [(Path(s).name,sha(Path(s))) for s in p.read_text().splitlines() if s.strip()]
  assert contents(p)==contents(q);relocated+=1
 rows.append({'name':d['name'],'receipt_sha256':sha(receipt),'reference_receipt_sha256':sha(ref)})
assert len(rows)==12,len(rows)
record={'passed':True,'compiler_sha256':compiler['sha256'],'complete_compiles':12,'byte_identical_products':identical,'relocated_resource_lists':relocated,'rows':rows};(work/'regression-identity.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'}))

from pathlib import Path
import json,os,sys
root=Path.cwd();sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/multi-fased-ingress';manifest_path=root/'.local/config-matrix/multi-tsi/catalog/inventory.json';manifest=json.loads(manifest_path.read_text());destination=root/'.local/config-matrix/baseline-corigine-fased-ingress-current';source_root=root/'.local/config-matrix/multi-tsi/initial-native';rows=[]
assert matrix.digest(manifest['frontend'])==manifest['frontend_sha256']
for target in manifest['targets']:
 if target['eligibility']=='excluded':continue
 key=matrix.input_identity(manifest,target);source=source_root/'inputs'/key;receipt=source/'result.json'
 if not receipt.exists():continue
 try:d=json.loads(receipt.read_text())
 except json.JSONDecodeError:continue
 assert d['target']==target['name'] and d['configs']==target['configs'] and d['input_schema']==matrix.INPUT_SCHEMA
 assert d['status'] in ['elaborated','elaboration_failed']
 output=destination/'inputs'/key
 if output.exists():raise AssertionError('refusing to overwrite source cache')
 output.mkdir(parents=True)
 for n,h in d['products'].items():
  p=source/n;assert p.resolve().is_relative_to(source.resolve()) and matrix.digest(p)==h
  q=output/n;q.parent.mkdir(parents=True,exist_ok=True);os.link(p,q);assert matrix.digest(q)==h
 for n in ['result.json','stdout.log','stderr.log']:
  p=source/n
  if p.is_file():os.link(p,output/n)
 rows.append({'target':target['name'],'identity':key,'source_receipt':str(receipt),'source_receipt_sha256':matrix.digest(receipt),'destination':str(output),'status':d['status'],'products':d['products']})
record={'inventory':str(manifest_path),'inventory_sha256':matrix.digest(manifest_path),'frontend_sha256':manifest['frontend_sha256'],'scope':'Reuse only completed immutable source receipts from the identical frozen inventory/frontend/config identities. No compiler rows or products are copied. Elaboration failures remain failed eligible candidates.','source_receipts':rows};matrix.write_json(work/'named-source-cache-reuse.json',record);print('reused',len(rows),'exact source receipts')

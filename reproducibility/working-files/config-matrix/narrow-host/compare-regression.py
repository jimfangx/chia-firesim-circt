from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
sha=matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt')
def key(r):return r['target'],r['platform'],json.dumps(r['settings'],sort_keys=True)
old={}
for p in list((ROOT/'.local/config-matrix/v80-native/rows').glob('*/result.json'))+list((ROOT/'.local/config-matrix/v80-regression/rows').glob('*/result.json')):
 r=json.loads(p.read_text())
 if r['compiler_sha256']=='012012865fbb73f5c7a5ad4883680dc2477b2cf17d44af72d17c283e0ed93974' and r['status']=='compiled':old[key(r)]=(p,r)
results=[]
for p in (ROOT/'.local/config-matrix/narrow-host-regression/rows').glob('*/result.json'):
 r=json.loads(p.read_text());assert r['compiler_sha256']==sha and r['status']=='compiled';q,s=old[key(r)];assert r['inputs']==s['inputs'];identical=[]
 products,error=matrix.complete_files(p.parent/'candidate',r['platform']);assert not error and products==r['products']
 for name,h in r['products'].items():
  if name=='firrtl_black_box_resource_files.f':
   a=(p.parent/'candidate'/name).read_text().replace(str(p.parent/'candidate'),'CANDIDATE')
   b=(q.parent/'candidate'/name).read_text().replace(str(q.parent/'candidate'),'CANDIDATE');assert a==b
  else:assert s['products'][name]==h,(p,name);identical.append(name)
 results.append({'old_receipt':str(q),'new_receipt':str(p),'platform':r['platform'],'profile':r['profile'],'byte_identical_products':len(identical),'path_normalized':['firrtl_black_box_resource_files.f']})
assert len(results)==8,len(results)
matrix.write_json(ROOT/'.local/config-matrix/narrow-host/regression-comparison.json',{'compiler_sha256':sha,'rows':results,'byte_identical_products':sum(r['byte_identical_products'] for r in results)})
print('All eight exact-input U250/F2/Corigine/V80 regressions retained',sum(r['byte_identical_products'] for r in results),'byte-identical products')

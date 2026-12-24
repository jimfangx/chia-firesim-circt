from pathlib import Path
import hashlib,json
base=Path('/scratch/jfx/fsim-circt/.local/config-matrix');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(scope):
 out={}
 for p in (base/scope/'rows').glob('*/result.json'):
  d=json.loads(p.read_text())
  if d['status']=='compiled':out[(d['target'],d['platform'],d['settings']['memory'])]=(p,d)
 return out
refs=load('lbp32-native')|load('relative-rtl-native')|load('fcfs-llc-native');rows=[]
for scope in ['nitefury-regressions','nitefury-final-regressions']:
 for key,(p,d) in load(scope).items():
  q,r=refs[key];assert d['inputs']==r['inputs'];assert set(d['products'])==set(r['products']);identical=relocations=0
  for name,h in d['products'].items():
   assert sha(p.parent/'candidate'/name)==h and sha(q.parent/'candidate'/name)==r['products'][name]
   if h==r['products'][name]:identical+=1;continue
   assert name=='firrtl_black_box_resource_files.f',(key,name)
   a=(p.parent/'candidate'/name).read_text().splitlines();b=(q.parent/'candidate'/name).read_text().splitlines()
   assert [Path(x).name for x in a]==[Path(x).name for x in b] and [sha(Path(x)) for x in a]==[sha(Path(x)) for x in b];relocations+=1
  rows.append({'target':d['target'],'platform':d['platform'],'memory':d['settings']['memory'],'compiler_sha256':d['compiler_sha256'],'reference_compiler_sha256':r['compiler_sha256'],'receipt':str(p),'receipt_sha256':sha(p),'reference_receipt':str(q),'reference_receipt_sha256':sha(q),'identical_products':identical,'path_only_resource_manifests':relocations})
(base/'nitefury-streams/regression-identity.json').write_text(json.dumps({'passed':True,'pairs':len(rows),'rows':rows},indent=2)+'\n');print(len(rows),'unchanged pairs;',sum(r['identical_products'] for r in rows),'identical products;',sum(r['path_only_resource_manifests'] for r in rows),'relocated resource lists')

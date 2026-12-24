from pathlib import Path
import json,hashlib
base=Path('/scratch/jfx/fsim-circt/.local/config-matrix');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(scope):
 result={}
 for p in (base/scope/'rows').glob('*/result.json'):
  d=json.loads(p.read_text())
  if d['status']=='compiled':result[(d['target'],d['platform'],d['settings']['memory'])]=(p,d)
 return result
current=load('fcfs-llc-native')|load('fcfs-llc-regressions');refs=load('fased-read-translation-platforms')|load('fased-read-translation-crossbar-native')|load('lbp32-ddr-regressions')
rows=[]
for key,(p,d) in current.items():
 if key not in refs:continue
 q,r=refs[key];assert set(d['products'])==set(r['products']);identical=relocations=0
 for name,h in d['products'].items():
  assert sha(p.parent/'candidate'/name)==h and sha(q.parent/'candidate'/name)==r['products'][name]
  if h==r['products'][name]:identical+=1;continue
  assert name=='firrtl_black_box_resource_files.f',(key,name)
  a=(p.parent/'candidate'/name).read_text().splitlines();b=(q.parent/'candidate'/name).read_text().splitlines()
  assert [Path(x).name for x in a]==[Path(x).name for x in b] and [sha(Path(x)) for x in a]==[sha(Path(x)) for x in b];relocations+=1
 rows.append({'target':d['target'],'platform':d['platform'],'memory':d['settings']['memory'],'receipt':str(p),'receipt_sha256':sha(p),'reference':str(q),'reference_receipt_sha256':sha(q),'compiler_sha256':d['compiler_sha256'],'reference_compiler_sha256':r['compiler_sha256'],'identical_products':identical,'path_only_resource_manifests':relocations})
(base/'fcfs-llc/identity-verification.json').write_text(json.dumps({'passed':True,'checked_pairs':len(rows),'rows':rows},indent=2)+'\n')
print(len(rows),'pairs;',sum(x['identical_products'] for x in rows),'byte-identical products;',sum(x['path_only_resource_manifests'] for x in rows),'path-only manifests')

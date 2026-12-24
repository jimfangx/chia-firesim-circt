from pathlib import Path
import json,hashlib
base=Path('/scratch/jfx/fsim-circt/.local/config-matrix');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(scope):
 result={}
 for p in (base/scope/'rows').glob('*/result.json'):
  d=json.loads(p.read_text())
  if d['status']=='compiled':result[(d['target'],d['platform'],d['settings']['memory'])]=(p,d)
 return result
current=load('lbp32-native');ddr=load('lbp32-ddr-regressions');refs=load('fased-read-translation-platforms')|load('fased-read-translation-crossbar-native')
rows=[]
def compare(new,old,kind):
 p,d=new;q,r=old;assert set(d['products'])==set(r['products']);identical=relocations=0
 for name,h in d['products'].items():
  assert sha(p.parent/'candidate'/name)==h and sha(q.parent/'candidate'/name)==r['products'][name]
  if h==r['products'][name]:identical+=1;continue
  assert name=='firrtl_black_box_resource_files.f',(d['target'],d['platform'],name)
  a=(p.parent/'candidate'/name).read_text().splitlines();b=(q.parent/'candidate'/name).read_text().splitlines()
  assert [Path(x).name for x in a]==[Path(x).name for x in b] and [sha(Path(x)) for x in a]==[sha(Path(x)) for x in b];relocations+=1
 rows.append({'kind':kind,'target':d['target'],'platform':d['platform'],'memory':d['settings']['memory'],'receipt':str(p),'receipt_sha256':sha(p),'reference':str(q),'reference_receipt_sha256':sha(q),'identical_products':identical,'path_only_resource_manifests':relocations})
for (target,platform,memory),new in current.items():
 if target=='chipyard.RocketConfig' and memory=='LBP32R32W':compare(new,current[(target,platform,'')],'edge-bound LBP32 equals default for maxFlight10')
 if target=='chipyard.MultiSimLLCChipletRocketConfig' and not memory:compare(new,refs[(target,platform,memory)],'existing default behavior retained')
for key,new in ddr.items():
 if key in refs:compare(new,refs[key],'existing DDR behavior retained')
(base/'lbp32/identity-verification.json').write_text(json.dumps({'passed':True,'checked_pairs':len(rows),'rows':rows},indent=2)+'\n')
print(len(rows),'pairs;',sum(x['identical_products'] for x in rows),'byte-identical products;',sum(x['path_only_resource_manifests'] for x in rows),'path-only manifests')

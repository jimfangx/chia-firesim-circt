from pathlib import Path
import json,hashlib,collections,re
r=Path.cwd();base=r/'.local/config-matrix';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();current=sha(r/'.local/goldengate-circt-tests/goldengate-circt');old='edbba71a6c263ed4ed95e95dba3a5147d2270fcab89c5ef69123c37abfd94e8c';rows=[];products=0;relocations=0
for name in ['f1-native','vcu118-platform-regression']:
 rs=[(p,json.loads(p.read_text())) for p in (base/name/'rows').glob('*/result.json')];key=lambda j:(j['target'],j['profile'],json.dumps(j['inputs'],sort_keys=True));index={key(j):(p,j) for p,j in rs if j['compiler_sha256']==old and j['status']=='compiled'}
 for p,j in rs:
  if j['compiler_sha256']!=current:continue
  assert j['status']=='compiled';q,o=index[key(j)];assert set(j['products'])==set(o['products']);np=p.parent/'candidate';op=q.parent/'candidate'
  for f,h in j['products'].items():
   assert sha(np/f)==h and sha(op/f)==o['products'][f]
   if f=='firrtl_black_box_resource_files.f':
    a=(op/f).read_text();b=(np/f).read_text();assert a.replace(str(op),'CANDIDATE')==b.replace(str(np),'CANDIDATE')
    for x,y in zip(a.splitlines(),b.splitlines()):assert sha(Path(x))==sha(Path(y))
    relocations+=1
   else:
    assert h==o['products'][f],(p,f)
    products+=1
  rows.append({'current_receipt':str(p),'old_receipt':str(q),'products':len(j['products'])})
result={'compiler_sha256':current,'reference_compiler_sha256':old,'compared_rows':len(rows),'byte_identical_products':products,'equivalent_resource_manifest_relocations':relocations,'rows':rows};(base/'tracerv-widths/regression-verification.json').write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'})

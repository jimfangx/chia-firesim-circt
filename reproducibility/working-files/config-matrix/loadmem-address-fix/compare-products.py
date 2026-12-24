from pathlib import Path
import json,re,hashlib,collections
r=Path.cwd();base=r/'.local/config-matrix';out=base/'loadmem-address-fix';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();current=sha(r/'.local/goldengate-circt-tests/goldengate-circt');old='1619f353e2462b4d2a3ee826e3113b6c8d9e04c6e6200035dbeb49bc8beb6808'
names=['f1-native','f1-capacity','f1-instrumented','vcu118-platform-regression'];rows=[];index={}
key=lambda j:(j['target'],j['profile'],json.dumps(j['inputs'],sort_keys=True))
for name in names+['vcu118-native','vcu118-capacity','vcu118-instrumented']:
 for p in (base/name/'rows').glob('*/result.json'):
  j=json.loads(p.read_text())
  if j['compiler_sha256']==old and j['status']=='compiled':index[key(j)]=(p,j)
  if j['compiler_sha256']==current and name in names and j['status']=='compiled':rows.append((p,j))
comparisons=[];missing=[];identical=0;changed=0
mods=lambda s:dict(re.findall(r'(?ms)^module (\w+)\b(.*?)^endmodule',s))
for p,j in rows:
 if key(j) not in index:missing.append(str(p));continue
 q,o=index[key(j)];newdir=p.parent/'candidate';olddir=q.parent/'candidate'
 assert set(j['products'])==set(o['products'])
 changes=[]
 for f,h in j['products'].items():
  assert sha(newdir/f)==h and sha(olddir/f)==o['products'][f]
  if h==o['products'][f]:identical+=1;continue
  changes.append(f);changed+=1
  if f.endswith('.sv'):
   a=(olddir/f).read_text();b=(newdir/f).read_text();aa=mods(a);bb=mods(b);assert aa.keys()==bb.keys();diff=[n for n in aa if aa[n]!=bb[n]];assert diff==['GGLoadMemReadRequests'],diff
   # Compare all text outside the one intentionally corrected module too.
   pattern=r'(?ms)^module GGLoadMemReadRequests\b.*?^endmodule'
   assert re.sub(pattern,'READ_ADDRESS_HELPER',a)==re.sub(pattern,'READ_ADDRESS_HELPER',b)
  elif f.endswith('.memory-origins.json'):
   a=json.loads((olddir/f).read_text());b=json.loads((newdir/f).read_text());a.pop('binding');binding=b.pop('binding');assert a==b
   emitted=(newdir/'FireSim-generated.sv').read_bytes()[:binding['bytes']];assert hashlib.sha256(emitted).hexdigest()==binding['sha256']
  elif f=='firrtl_black_box_resource_files.f':
   a=(olddir/f).read_text();b=(newdir/f).read_text();assert a.replace(str(olddir),'CANDIDATE')==b.replace(str(newdir),'CANDIDATE')
   for x,y in zip(a.splitlines(),b.splitlines()):assert sha(Path(x))==sha(Path(y))
  else:raise AssertionError((p,f))
 comparisons.append({'old_receipt':str(q),'new_receipt':str(p),'target':j['target'],'profile':j['profile'],'changed_products':changes,'all_other_modules_byte_identical':True})
result={'compiler_sha256':current,'reference_compiler_sha256':old,'compared_rows':len(comparisons),'identical_products':identical,'changed_products':changed,'comparisons':comparisons,'newly_tested_without_matching_1619_input':missing};(out/'product-comparison.json').write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k not in ['comparisons','newly_tested_without_matching_1619_input']});print('unmatched',len(missing))

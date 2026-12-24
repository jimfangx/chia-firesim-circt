from pathlib import Path
import json,sys,re
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
compiler=matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt')
def key(r):return r['target'],r['platform'],json.dumps(r['settings'],sort_keys=True)
previous={}
for base in ['groundtest-regression','groundtest-platforms']:
 for p in (ROOT/'.local/config-matrix'/base/'rows').glob('*/result.json'):
  r=json.loads(p.read_text())
  if r['status']=='compiled' and r['compiler_sha256']=='ffd0da6387b225ddaa6cee989d8bde7ba76aec9e2c535f709a3a804c3fb56f65':previous[key(r)]=(p,r)
results=[]
for p in (ROOT/'.local/config-matrix/corigine-native/rows').glob('*/result.json'):
 r=json.loads(p.read_text())
 if r['status']!='compiled' or r['compiler_sha256']!=compiler or key(r) not in previous:continue
 q,s=previous[key(r)];assert r['inputs']==s['inputs'],(p,q)
 old=q.parent/'candidate';new=p.parent/'candidate'
 a=(old/'FireSim-generated.sv').read_text();b=(new/'FireSim-generated.sv').read_text()
 expected,count=re.subn(r"(assign out_bits_len = in_0_valid \? in_0_bits_len : 34'h)80000000;",r'\g<1>2000000;',a)
 assert count==1 and expected==b,(p,'changes beyond the 16GiB -> 256MiB zero-fill constant')
 a=json.loads((old/'FireSim-generated.memory-origins.json').read_text());b=json.loads((new/'FireSim-generated.memory-origins.json').read_text())
 assert a.pop('binding')!=b.pop('binding') and a==b
 identical=[]
 for name,sha in r['products'].items():
  if name in ['FireSim-generated.sv','FireSim-generated.memory-origins.json']:continue
  if name=='firrtl_black_box_resource_files.f':
   assert (old/name).read_text().replace(str(old),'CANDIDATE')==(new/name).read_text().replace(str(new),'CANDIDATE')
  else:assert s['products'][name]==sha,(p,name);identical.append(name)
 results.append({'old_receipt':str(q),'new_receipt':str(p),'unchanged_products':len(identical),'sv_changes':'one allocated zero-fill constant','memory_origins_changes':'SV byte/hash binding only'})
assert len(results)==12,len(results)
matrix.write_json(ROOT/'.local/config-matrix/corigine/small-memory-comparison.json',{'compiler_sha256':compiler,'rows':results})
print('Verified',len(results),'exact-input small-memory comparisons; one intended RTL constant change in every case')

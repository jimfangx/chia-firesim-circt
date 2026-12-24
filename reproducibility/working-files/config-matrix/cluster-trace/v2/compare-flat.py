from pathlib import Path
import json,hashlib,re
b=Path('.local/config-matrix');wanted={}
for p in (b/'cluster-trace-v2-native/rows').glob('*/result.json'):
 j=json.loads(p.read_text())
 if j['target']!='chipyard.ClusteredRocketConfig':assert j['status']=='compiled';wanted[j['target']]=(p,j)
refs={name:[] for name in wanted}
for name in ['no-dram-native','no-dram-empty','baseline-current-u250','vcu118-platform-regression','f1-native','v80-native','corigine-native','runner-concurrent-smoke']:
 for p in (b/name/'rows').glob('*/result.json'):
  j=json.loads(p.read_text())
  if j.get('status')!='compiled' or j.get('target') not in wanted:continue
  q,n=wanted[j['target']]
  if j['platform']==n['platform'] and j['settings']==n['settings'] and json.loads((Path(j['input_dir'])/'result.json').read_text()).get('configs')==json.loads((Path(n['input_dir'])/'result.json').read_text()).get('configs'):refs[j['target']].append((p,j))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pattern=re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|\\\S+|[A-Za-z_$][A-Za-z0-9_$]*|\d+|\S')
def tokens(p):
 h=hashlib.sha256()
 for m in pattern.finditer(p.read_text()):
  s=m.group()
  if not s.startswith(('//','/*')):h.update(s.encode());h.update(b'\0')
 return h.hexdigest()
rows=[]
for target,(p,j) in wanted.items():
 assert refs[target],target;q,k=refs[target][0];old=q.parent/'candidate';new=p.parent/'candidate';same=relocated=0;debug=[];assert set(j['products'])==set(k['products'])
 for f,h in j['products'].items():
  assert sha(new/f)==h and sha(old/f)==k['products'][f]
  if h==k['products'][f]:same+=1
  elif f=='firrtl_black_box_resource_files.f':
   a=(old/f).read_text();z=(new/f).read_text();assert a.replace(str(old.resolve()),'CANDIDATE')==z.replace(str(new.resolve()),'CANDIDATE');assert all(sha(Path(x))==sha(Path(y)) for x,y in zip(a.splitlines(),z.splitlines()));relocated+=1
  elif f.endswith('.sv'):
   assert tokens(old/f)==tokens(new/f),(target,f,'RTL code changed');debug.append({'product':f,'difference':'source-location comments/formatting only','verilog_token_sha256':tokens(new/f)})
  elif f.endswith('.memory-origins.json'):
   a=json.loads((old/f).read_text());z=json.loads((new/f).read_text());a.pop('binding');z.pop('binding');assert a==z,(target,'memory origins changed');debug.append({'product':f,'difference':'binding to the updated commented RTL prefix only'})
  else:raise AssertionError((target,f,'unclassified change'))
 rows.append({'target':target,'receipt':str(p.resolve()),'reference':str(q.resolve()),'receipt_sha256':sha(p),'reference_sha256':sha(q),'identical_products':same,'equivalent_resource_manifest_relocations':relocated,'debug_location_changes':debug});print(target,same,relocated,debug,flush=True)
assert len(rows)==3
(b/'cluster-trace/v2/regression-verification.json').write_text(json.dumps({'compared_rows':len(rows),'rows':rows},indent=2)+'\n')

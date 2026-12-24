from pathlib import Path
import json,hashlib
b=Path('.local/config-matrix');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();wanted={'chipyard.RocketConfig','chipyard.MMIOScratchpadOnlyRocketConfig','chipyard.EmptyChipTopConfig'};refs={};rows=[]
for p in (b/'cluster-trace-v2-native/rows').glob('*/result.json'):
 d=json.loads(p.read_text())
 if d['target'] in wanted and d['status']=='compiled':refs[d['target']]=(p,d)
for p in (b/'multichip-adapted-native/rows').glob('*/result.json'):
 d=json.loads(p.read_text())
 if d['target'] not in wanted:continue
 assert d['status']=='compiled';q,old=refs[d['target']];assert d['platform']==old['platform'] and d['settings']==old['settings'] and d['compiler_sha256']==old['compiler_sha256'];before=json.loads((Path(old['input_dir'])/'result.json').read_text())['configs'];after=json.loads((Path(d['input_dir'])/'result.json').read_text())['configs'];assert after==['firechip.chip.WithFireSimMultiChipAdapters']+before
 assert d['products'].keys()==old['products'].keys();same=relocated=0
 for name,h in d['products'].items():
  a=q.parent/'candidate'/name;z=p.parent/'candidate'/name;assert sha(a)==old['products'][name] and sha(z)==h
  if h==old['products'][name]:same+=1
  elif name=='firrtl_black_box_resource_files.f':
   x=a.read_text();y=z.read_text();assert x.replace(str(a.parent.resolve()),'CANDIDATE')==y.replace(str(z.parent.resolve()),'CANDIDATE');assert all(sha(Path(u))==sha(Path(v)) for u,v in zip(x.splitlines(),y.splitlines()));relocated+=1
  else:raise AssertionError((d['target'],name,'unexpected product difference'))
 rows.append({'target':d['target'],'receipt':str(p.resolve()),'receipt_sha256':sha(p),'reference':str(q.resolve()),'reference_receipt_sha256':sha(q),'byte_identical_products':same,'equivalent_resource_manifest_relocations':relocated})
assert len(rows)==3
(b/'multichip-adaptation/flat-verification.json').write_text(json.dumps({'passed':True,'scope':'Three flat named targets; new multi-chip adapter has no effect on their generated hardware','rows':rows},indent=2)+'\n');print(json.dumps(rows,indent=2))

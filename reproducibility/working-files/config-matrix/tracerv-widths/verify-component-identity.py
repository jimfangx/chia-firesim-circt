from pathlib import Path
import re,json,hashlib
r=Path.cwd();w=r/'.local/config-matrix/tracerv-widths';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();record=json.loads((w/'production-verification.json').read_text());samples={};test_cycles=0
folders=['production-ibex','production-mixed-0','production-mixed-1','production-mixed-2']+[p.name for p in sorted(w.glob('production-feature-*')) if p.is_dir() and (p/'verification.json').is_file()]
for folder in folders:
 p=w/folder/'verification.json';j=json.loads(p.read_text());assert j['passed'];test_cycles+=j['cycles']
 for row in j['rows']:
  for f,h in row['sources'].items():assert sha(Path(f))==h
  paths=row['sources'];engine=next(Path(f) for f in paths if f.endswith('GGTracerVTokenEngine.sv'));bank=next(Path(f) for f in paths if f.endswith('GGTracerVTriggerConfig.sv'))
  samples[(row['case']['parameters'].__repr__(),sha(engine),sha(bank))]=str(p)
covered=[];missing=[]
for row in record['rows']:
 if row['status']!='compiled':continue
 receipt=Path(row['receipt']);s=(receipt.parent/'candidate/FireSim-generated.sv').read_text()
 for ordinal,component in enumerate(row['components']):
  key=component['key'];v=[key[n] for n in ['retireWidth','iaddrWidth','insnWidth','causeWidth','tvalWidth']]+[key.get('wdataWidth') or 0];suffix='_'+str(ordinal) if ordinal else '';hashes=[]
  for m in ['GGTracerVTokenEngine','GGTracerVTriggerConfig']:
   b=re.search(r'(?ms)^module '+m+suffix+r'\b.*?^endmodule',s)[0];b=re.sub(r'\b'+m+suffix+r'\b',m,b)+'\n';hashes.append(hashlib.sha256(b.encode()).hexdigest())
  sample=samples.get((repr(v),*hashes))
  result={'receipt':str(receipt),'ordinal':ordinal,'key':key,'canonical_component_sha256':hashes,'replay':sample}
  (covered if sample else missing).append(result)
assert not missing,missing[:2]
(w/'component-identity.json').write_text(json.dumps({'compiler_sha256':record['compiler_sha256'],'actual_production_replay_cycles':test_cycles,'covered_components':len(covered),'covered_rows':sum(x['status']=='compiled' for x in record['rows']),'rows':covered},indent=2)+'\n');print('Production replay cycles',test_cycles,'covers',len(covered),'actual emitted component pairs by byte identity')

import sys,csv
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from generate import *
import audit_history as ah
ah.capabilities()
ah.OUT=HERE
gaps=list(csv.DictReader(open(OUT/'targeted/requested-gaps.csv')))
targets={r['target'] for r in gaps}
pins=defaultdict(set)
for r in gaps:
 x=read(LOCAL/r['source'])
 if ah.input_pair(x.get('inputs')):pins[ah.input_pair(x['inputs'])].add(r['target'])
for d in ['spi-public-api-validation-20261122','ara-original-resource-F2-baselines-20261123']:
 for f in (LOCAL/d/'inputs').glob('*/result.json'):
  x=read(f)
  if x['target'] in targets:pins[ah.input_pair(x['products'])].add(x['target'])
raw,eff,planned,info=ah.historical(targets,set(),pins)
write(HERE/'scan.json',info)
with (HERE/'history.jsonl').open('w') as f:
 for k in sorted(set(raw)|set(eff)|set(planned)):
  print(json.dumps([k,raw.get(k),eff.get(k),planned.get(k)]),file=f)
print(info['files_scanned'],info['key_counts'],info['parse_errors'][:3],info['unparsed_platform_profiles'])

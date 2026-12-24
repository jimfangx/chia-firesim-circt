"""Summarize each original case once. Keep alternate hardware settings separate."""
from generate import *
import time
subset=set(read(OUT/'targeted/selection.json')['indices'])
features=defaultdict(Counter)
recipes=set()
prior=read(OUT/'inventory-coverage.json')
boards={b:set(v) for b,v in prior['receipts_by_board'].items()}
inventory=read(LOCAL/'current-source-inventory-20261120/inventory.json')
candidates={t['name'] for t in inventory['targets'] if t['eligibility']=='candidate'}
six=('u200','u250','u280','f2','vcu118','corigin')
byboard={b:Counter() for b in BOARDS}
ts=defaultdict(set)
families=defaultdict(set)
fails=[]
pending=[]
queues={}
for d in sorted(MAIN.glob('next-batch-*')):
 if not (d/'run/ledger.jsonl').exists():continue
 rows=list(lines(d/'cases.jsonl'))
 events={x['index']:x for x in lines(d/'run/ledger.jsonl') if x['event']=='terminal'}
 results={}
 for p in d.glob('replay/*/ledger.jsonl'):
  for x in lines(p):
   if x['event']=='terminal' and x['status']=='audited':
    assert x['case']==rows[x['index']]['case']
    results[x['index']]='replay'
 for p in d.glob('timeout-recovery/case-*/result.json'):
  x=read(p)
  if x['status']=='audited' and x['case']==rows[x['index']]['case']:results[x['index']]='replay'
 for p in d.glob('capacity-recovery/original-case-resolutions.json'):
  for x in read(p)['cases']:
   assert x['disposition']=='platform_capacity_incompatible'
   results[x['index']]='capacity'
 for p in d.glob('vcu118-recovery/case-resolutions.json'):
  data=read(p)
  assert data['unresolved']==0
  for x in data['cases']:
   assert Path(x['audited_replay']).exists()
   results[x['index']]='variant'
 for p in d.glob('control-replays.jsonl'):
  for x in lines(p):
   if x['status']=='audited':results[x['index']]='variant'
 q=Counter()
 for i,row in enumerate(rows):
  if d==OUT and i not in subset:continue
  c=row['case']
  b,t=c['platform'],c['target']
  e=events.get(i)
  if e:assert e.get('case',c)==c and e.get('platform',b)==b and e.get('case_id',t)==t
  status='pending' if not e else 'original' if e['status']=='audited' else results.get(i,'failed')
  byboard[b][status]+=1
  q[status]+=1
  if status=='failed':fails.append([d.name,i,b,t])
  if status=='pending':pending.append([d.name,i])
  if status in ('original','replay','variant'):
   ts[b].add(t)
   if t in candidates:boards[b].add(t)
   recipes.add(identity(c))
   s=c['settings']
   for k in LEVELS:
    if s[k]!=DEFAULTS[k]:features[b][s[k]]+=1
   if status=='original':
    audit=e.get('audit') or {}
    for widget,n in audit.get('debug_widgets',{}).items():
     if n:features[b][widget]+=1
    if audit.get('fased',{}).get('applicable'):features[b]['FASED_'+timing_model(s['memory'])]+=1
   if row.get('audit',{}).get('fased_models'):families[b].add(timing_model(c['settings']['memory']))
 queues[d.name]=q
alltargets=set.union(*ts.values())
summary={'as_of_utc':time.strftime('%Y-%m-%d %H:%M:%S',time.gmtime()),'batches':queues,'platforms':byboard,'totals':sum(byboard.values(),Counter()),'targets':len(alltargets),'all_ten':len(set.intersection(*ts.values())),'unresolved':fails,'tested_targets':{k:sorted(v) for k,v in ts.items()},'timing_profiles':{k:sorted(v) for k,v in families.items()}}
print(summary['totals'],len(alltargets),summary['all_ten'],fails[:6])
for b,v in byboard.items():print(b,sum(v[a] for a in ('original','replay','variant')),len(ts[b]),v)
import csv
for folder in ('standalone-bringup-frontend-20261120','standalone-bringup-platforms-20261120'):
 for r in read(LOCAL/folder/'native-results.json')['cases']:
  assert r['target']=='chipyard.ChipBringupHostConfig'
  if r['status']=='compiled' and r['returncode']==0 and r['products'] and r['sdk_returncode']==0:
   boards[r['platform']].add(r['target'])
dest=OUT/'targeted'
union=set.union(*boards.values())
six_common=set.intersection(*(boards[b] for b in six))
ten_common=set.intersection(*boards.values())
print('distinct recipes',len(recipes),'candidates',len(candidates),'any',len(union),'all six',len(six_common),'all ten',len(ten_common))
print('pairs',sum(len(boards[b]) for b in six),sum(map(len,boards.values())))
print('missing',sorted(candidates-union))
print('December all six',len(set.intersection(*(ts[b] for b in six))))
for b in BOARDS:
 print(b,len(boards[b]),'all six missing',len(union-boards[b]),'widgets',features[b]['AutoCounterBridgeModule'], 'memory',len(set(LEVELS['memory'])&set(features[b])), {k:v for k,v in features[b].items() if k.startswith('FASED_')})
with (dest/'candidate-platforms.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow(['candidate',*BOARDS,'all_requested','all_ten'])
 for t in sorted(candidates):
  w.writerow([t,*['pass' if t in boards[b] else '' for b in BOARDS],int(t in six_common),int(t in ten_common)])
summary.update(distinct_requested_recipes=len(recipes),features=features,source_inventory=dict(candidates=len(candidates),any_board=len(union),all_six=len(six_common),all_ten=len(ten_common),without_evidence=sorted(candidates-union),by_board={b:len(v) for b,v in boards.items()}))
write(dest/'cumulative.json',summary)
baseline={}
for p in (LOCAL/'current-source-baseline-20261120').glob('rows/*/result.json'):
 r=read(p)
 t,b=r['target'],r['platform']
 if b in six and t in candidates-boards[b]:
  stderr=r.get('stderr_tail','')
  reason='capacity' if 'exceeds physical host memory capacity' in stderr else r['status']
  baseline[t,b]=[t,b,'yes' if t in union else 'no',reason,stderr[:500],str(p.relative_to(LOCAL))]
assert len(baseline)==sum(len(candidates-boards[b]) for b in six)
with (dest/'requested-gaps.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow(['target','platform','passed_elsewhere','november_baseline','historical_diagnostic','source'])
 w.writerows(baseline[k] for k in sorted(baseline))
print(Counter((r[2],r[3]) for r in baseline.values()))
print(Counter(r[0] for r in baseline.values() if r[3]=='compile_failed'))

"""Summarize each original case once. Keep alternate hardware settings separate."""
from generate import *
import time
byboard={b:Counter() for b in BOARDS}
ts=defaultdict(set)
families=defaultdict(set)
fails=[]
pending=[]
queues={}
for d in sorted(MAIN.glob('next-batch-*')):
 if d==OUT or not (d/'run/ledger.jsonl').exists():continue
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
   if row.get('audit',{}).get('fased_models'):families[b].add(timing_model(c['settings']['memory']))
 queues[d.name]=q
alltargets=set.union(*ts.values())
summary={'as_of_utc':time.strftime('%Y-%m-%d %H:%M:%S',time.gmtime()),'batches':queues,'platforms':byboard,'totals':sum(byboard.values(),Counter()),'targets':len(alltargets),'all_ten':len(set.intersection(*ts.values())),'unresolved':fails,'tested_targets':{k:sorted(v) for k,v in ts.items()},'timing_profiles':{k:sorted(v) for k,v in families.items()}}
print(summary['totals'],len(alltargets),summary['all_ten'],fails[:6])
for b,v in byboard.items():print(b,sum(v[a] for a in ('original','replay','variant')),len(ts[b]),v)
write(OUT/'coverage.json',summary)

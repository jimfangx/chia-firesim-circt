from common import *
import time
out=HERE/'coverage'
out.mkdir(exist_ok=True)
six=('u200','u250','u280','vcu118','corigin','f2')
base=read(OUT/'targeted/cumulative.json')
with (OUT/'targeted/candidate-platforms.csv').open() as f:
 rows=list(csv.DictReader(f))
names={r['candidate'] for r in rows}
cells={(r['candidate'],b):'pass' for r in rows for b in BOARDS if r[b]=='pass'}
initial=set(cells)
additions=Counter()
audited=Counter()
modes=Counter()
failures=[]
for folder in [G,HERE]:
 m=read(folder/'manifest.json')
 assert m['compiler_sha256']==matrix.digest(compiler)
 events=list(lines(folder/'run/ledger.jsonl'))
 assert all(e['manifest_sha256']==matrix.digest(folder/'manifest.json') for e in events)
 results=[e for e in events if e['event'] in ('terminal','blocked')]
 assert sorted(e['index'] for e in results)==list(range(len(m['tests'])))
 for e in results:
  r=m['tests'][e['index']]
  c=e['case']
  assert c==r['case']
  t,b=c['target'],c['platform']
  assert t in names and b in six
  if e['event']=='blocked':
   assert e['reason']=='elaboration_failed' and (t,b) not in initial
   cells[t,b]='blocked at elaboration'
  elif e['status']=='capacity_rejection_verified':
   assert r['requested_bytes']>r['available_bytes'] and e['compiler']['returncode']==1
   cells[t,b]='over capacity'
  elif e['status']=='audited':
   assert e['compiler']['returncode']==0 and e['audit']['products']
   audited[b]+=1
   if cells.get((t,b))!='pass': additions[folder.name]+=1
   cells[t,b]='pass'
   if r['kind']=='counter':
    assert e['audit']['counter_labels']==r['labels'] and len(r['labels'])==10
    modes[b,c['settings']['counter']]+=1
  else:failures.append(e['index'])
for b in six:
 assert modes[b,'WithAutoCounter']==modes[b,'WithAutoCounterPrintf']==2
assert not failures
def stats():
 passed={b:{t for t in names if cells.get((t,b))=='pass'} for b in BOARDS}
 return dict(any_board=len(set.union(*passed.values())),all_six=len(set.intersection(*(passed[b] for b in six))),all_ten=len(set.intersection(*passed.values())),by_board={b:len(passed[b]) for b in BOARDS},pairs=sum(len(passed[b]) for b in six),missing=sorted(names-set.union(*passed.values())))
raw=stats()
for p in (LOCAL/'baseline-current-u250/rows').glob('*/result.json'):
 r=read(p)
 if r['target'] not in ('chipyard.TetheredChipLikeRocketConfig','chipyard.VerilatorCITetheredChipLikeRocketConfig') or r['status']!='compiled':continue
 a=Path(r['input_dir'])/'FireSim.anno.json'
 assert matrix.digest(a)==r['inputs']['FireSim.anno.json']
 assert {x['widgetClass'] for x in read(a) if x.get('widgetClass')}=={'midas.widgets.'+n+'BridgeModule' for n in ('Clock','PeekPoke','ResetPulse')}
 cells[r['target'],'u250']='retest harness'
for t in names:
 if cells.get((t,'f2'))=='pass':
  for b in six:
   if cells[t,b]=='blocked at elaboration':cells[t,b]='adapted clock tested on F2 only'
counts=Counter(cells[t,b] for t in names for b in six)
assert counts['retest harness']==2
overall=stats()
print(raw,overall,counts,additions)
print('boards')
for b in six:print(b,Counter(cells[t,b] for t in names),audited[b])
print('all',Counter(t for (t,b),v in cells.items() if v=='blocked at elaboration'))
with (out/'matrix.csv').open('w',newline='') as f,(out/'remaining.csv').open('w',newline='') as g:
 w=csv.writer(f);u=csv.writer(g)
 w.writerow(['target',*BOARDS]);u.writerow(['target','platform','reason'])
 for t in sorted(names):
  w.writerow([t,*[cells.get((t,b),'no recorded pass') for b in BOARDS]])
  for b in six:
   if cells[t,b]!='pass':u.writerow([t,b,cells[t,b]])
write(out/'summary.json',dict(as_of_utc=time.strftime('%Y-%m-%d %H:%M:%S',time.gmtime()),candidates=len(names),historical=raw,adjusted=overall,six_outcomes=counts,added_pairs=additions,latest_passes=audited,december_successful_cases=sum(base['totals'][k] for k in ('original','replay','variant'))+sum(audited.values()),notes=['Includes adapted targets across compiler versions and the EmptyChipTop smoke test.','Two historical U250 tethered harnesses lack observable DUT bridges and need retesting.','Connected chiplet tests do not count for standalone variants.']))

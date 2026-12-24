"""Select only new coverage from the unlaunched parity manifest."""
from generate import *
from audit_history import key,input_pair
import csv

dest=OUT/'targeted'
scan=read(dest/'scan.json')
assert not scan['parse_errors'] and not scan['unparsed_platform_profiles']
parent=read(OUT/'summary.json')
assert matrix.digest(OUT/'cases.jsonl')==parent['manifest_sha256']
rows=list(lines(OUT/'cases.jsonl'))
history=defaultdict(set)
for (t,b,r,n),ran,planned in lines(dest/'history.jsonl'):
    assert ran or planned
    history[t,b].add(tuple(r))
nondefault={t for (t,b),options_seen in history.items() if any(any(x) for x in options_seen)}
classes=['unseen_board','baseline_gap','first_options']
taken=set()
counts=Counter()
family_counts=Counter()
selection=[]
def select(r,kind):
    c=r['case']
    t,b=c['target'],c['platform']
    normalized=key(t,b,c['settings'],set(),True)[2]
    assert normalized not in history[t,b] and any(normalized)
    assert not any(any(x) for x in history[t,b])
    assert (t,b) not in taken
    taken.add((t,b))
    counts[b]+=1
    family_counts[r['focus'],b]+=1
    selection.append(dict(index=r['next_batch_index'],reason=kind,target=t,platform=b,focus=r['focus'],
                          previous_profiles=len(history[t,b]),profile=r['effective_profile'],flags=' '.join(r['platform_flags']),
                          estimate_seconds=r['estimate_seconds']))
    assert input_pair(r['prerequisite_evidence']['input_sha256'])
pool=defaultdict(list)
for r in rows:
    c=r['case']
    t,b=c['target'],c['platform']
    if r['batch_stage']!='platform_match' or any(any(x) for x in history[t,b]):continue
    if not history[t,b]:select(r,'unseen_board')
    elif r['baseline_board']!=b:select(r,'baseline_gap')
    elif t not in nondefault:pool[t].append(r)
for t in sorted(pool,key=lambda t:(len(pool[t]),t)):
    if any(target==t for target,_ in taken):continue
    def score(r):
        b=r['case']['platform']
        return (family_counts[r['focus'],b],counts[b],r['estimate_seconds'],b)
    select(min(pool[t],key=score),'first_options')
selection.sort(key=lambda x:(classes.index(x['reason']),x['estimate_seconds'],x['index']))
assert len(selection)==len(taken)
assert not (OUT/'run/ledger.jsonl').exists()
with (dest/'matrix.csv').open('w') as stream:
    w=csv.DictWriter(stream,fieldnames=selection[0].keys())
    w.writeheader()
    w.writerows(selection)
summary=dict(parent_sha256=parent['manifest_sha256'],scan_sha256=matrix.digest(dest/'history.jsonl'),
             indices=[s['index'] for s in selection],count=len(selection),targets=len({t for t,b in taken}),
             platforms=counts,reasons=Counter(x['reason'] for x in selection),
             serial_seconds=sum(s['estimate_seconds'] for s in selection),csv_sha256=matrix.digest(dest/'matrix.csv'))
write(dest/'selection.json',summary)
print(summary)

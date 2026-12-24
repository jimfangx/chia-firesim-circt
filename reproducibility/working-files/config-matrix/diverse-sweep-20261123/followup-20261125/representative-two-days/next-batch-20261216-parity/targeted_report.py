"""Reconcile launch-time metadata with supplemental historical receipts."""
import csv
from generate import OUT, read, lines, matrix
from audit_history import profile_case, key
from collections import Counter, defaultdict

dest = OUT / 'targeted'
selection = read(dest / 'selection.json')
for path, name in [('matrix.csv','csv'),('history.jsonl','scan'),('../cases.jsonl','parent')]:
    assert matrix.digest(dest / path) == selection[name+'_sha256']
extra = read(dest / 'standalone-audit.json')
assert not any(extra[k] for k in ('overlaps', 'unparsed', 'errors'))
profiles = defaultdict(set)
evidence = defaultdict(set)
for (t,b,p,n),ran,planned in lines(dest/'history.jsonl'):
    profiles[t,b].add(tuple(p))
    if ran:
        evidence[t,b].add(ran[0])
for t,b,profile,source in extra['matches']:
    board,settings=profile_case(profile,[])
    assert b == board
    profiles[t,b].add(key(t,b,settings,set(),True)[2])
    evidence[t,b].add(source)
with (dest/'matrix.csv').open() as stream:
    rows=list(csv.DictReader(stream))
assert [int(r['index']) for r in rows] == selection['indices']
nondefault = {t for (t,b),opts in profiles.items() if any(any(x) for x in opts)}
for r in rows:
    t,b=r['target'],r['platform']
    assert evidence[t,b] and not any(any(x) for x in profiles[t,b])
    r['reason']='first_nondefault_on_platform' if t in nondefault else 'first_nondefault_for_target'
    r['previous_profiles']=len(profiles[t,b])
    r['baseline_source']=min(evidence[t,b])
with (dest/'tests.csv').open('w') as stream:
    writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(Counter(r['reason'] for r in rows))
print(Counter(r['reason'] for r in {r['target']:r for r in rows}.values()))

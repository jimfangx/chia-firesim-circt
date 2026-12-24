"""Cross-check recipes against named queues and validate the comparison groups."""
from generate import *
from audit_history import key, input_pair

rows=list(lines(OUT/'cases.jsonl'))
caps=read(OUT/'capabilities.json')
digest=matrix.digest(OUT/'cases.jsonl')
assert digest==read(OUT/'summary.json')['manifest_sha256']
def recipe(c):
    return key(c['target'],c['platform'],c['settings'],set(),True)
selected={recipe(r['case']) for r in rows}
assert len(selected)==len(rows)
prior=set()
manifests={}
for d in [MAIN,*sorted(MAIN.glob('next-batch-*'))]:
    if d==OUT:continue
    for f in sorted(d.glob('*.jsonl')):
        if f.name=='history.jsonl':continue
        cases=[r['case'] for r in lines(f) if isinstance(r,dict) and r.get('case')]
        if not cases:continue
        assert not selected.intersection(map(recipe,cases)),f
        prior.update(c['target'] for c in cases)
        manifests[str(f.relative_to(MAIN))]=dict(rows=len(cases),sha256=matrix.digest(f))
groups=defaultdict(list)
owners={}
boards=defaultdict(set)
for i,r in enumerate(rows):
    c=r['case']
    t,b,s=c['target'],c['platform'],c['settings']
    pair=input_pair(r['prerequisite_evidence']['input_sha256'])
    assert pair and owners.setdefault(pair,t)==t
    assert all(caps[t].get(a,True) or not v for a,v in s.items())
    assert not s['counter'] or r['audit']['counter_labels']
    assert not s['memory'] or r['audit']['fased_models']
    assert not s['ila'] and s['nic_mode']=='normal'
    groups[t,b].append(r)
    boards[b].add(timing_model(s['memory']))
    if 'compare_to' in r:
        assert 0<=r['compare_to']<i
        ref=rows[r['compare_to']]['case']
        assert (t,b)==(ref['target'],ref['platform'])
        assert [a for a in s if s[a]!=ref['settings'][a]]==[r['changed_axis']]
assert set(boards)==set(BOARDS)
assert all({'frfcfs','fcfs','latency_pipe'}<=x for x in boards.values())
banked=counter=cache=0
for (t,b),tests in groups.items():
    start=tests[0]['case']['settings']
    assert tests[0]['batch_stage']=='stress'
    if caps[t]['counter']:
        counter+=1
        block=[x['case']['settings'] for x in tests[:6]]
        assert all(s['memory']==start['memory'] and s['ram']==start['ram'] and s['asserts']==start['asserts'] for s in block)
        assert {(s['counter'],bool(s['threading']),bool(s['prints'])) for s in block}=={
            ('',False,False),('',True,False),('WithAutoCounter',True,False),
            ('WithAutoCounter',False,False),('WithAutoCounter',True,True),('WithAutoCounterPrintf',True,True)}
    if caps[t]['memory']:
        controls=[r for r in tests if r['batch_stage']=='llc_control']
        assert len(controls)==1
        cache+=1
        other=controls[0]['case']['settings']['memory']
        assert llc_variant(start['memory'])==other
        banked+='Banked' in start['memory']
targets={t for t,b in groups}
assert targets==set(caps)
result=dict(manifest_sha256=digest,prior_queues=manifests,prior_queue_overlaps=0,
    new_target_names=sorted(targets-prior),returning_target_names=sorted(targets&prior),
    counter_groups=counter,llc_groups=cache,banked_groups=banked,
    llc_on_off_groups=cache-banked,platforms_with_all_three_timing_families=len(boards))
write(OUT/'comparison-checks.json',result)
print(len(manifests),'queues checked,',len(targets-prior),'new target names,',counter,'counter groups,',cache,'cache groups')

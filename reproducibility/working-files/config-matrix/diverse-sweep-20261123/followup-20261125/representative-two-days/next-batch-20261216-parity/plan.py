"""Compare matching FireSim settings on every eligible platform."""
from generate import *
from sources import sources
from audit_history import key,input_pair
from statistics import median
import shutil

def main():
    caps=read(OUT/'capabilities.json')
    profiles=read(OUT/'history-info.json')
    assert not profiles['parse_errors'] and not profiles['unparsed_platform_profiles']
    source=ROOT/'.local/goldengate-circt-tests/goldengate-circt'
    digest=matrix.digest(source)
    assert digest==read(MAIN/'next-batch-20261216/check-default/result.json')['compiler_sha256']
    compiler=OUT/'goldengate-circt'
    if not compiler.exists(): shutil.copy2(source,compiler)
    assert matrix.digest(compiler)==digest
    exclusions=read(MAIN/'already-tested-exclusions.json')
    assert set(caps).isdisjoint(exclusions['exclude_observed_interface_group_members'])
    assert set(caps).isdisjoint(exclusions['source_compositions_checked_separately']['bare_base_config_names'])
    assert set(FOCUS).isdisjoint(exclusions['exclude_short_names'])
    # Reject aliases of targets already set aside by the representative plan.
    excluded_names = set(exclusions['source_compositions_checked_separately']['bare_base_config_names'])
    alias_exclusions = {target:old for old,target in profiles['input_aliases'] if old in excluded_names}
    caps={t:v for t,v in caps.items() if t not in alias_exclusions}
    pins={pair:v for pair,v in sources().items() if pair[0] in caps}
    banned=set()
    by_lane=defaultdict(set)
    for (t,b,r,nic),executed,planned in lines(OUT/'history.jsonl'):
        k=(t,b,tuple(r),nic)
        banned.add(k)
        by_lane[t,b].add(tuple(r)+(nic or 'normal',))
    # Reject identical FIR/annotation payloads under different config names.
    owned={}
    for (t,b),info in pins.items():
        pair=input_pair(info['meta']['input_sha256'])
        assert owned.setdefault(pair,t)==t,(owned[pair],t)
    axes=AXES+('nic_mode',)
    memory=LEVELS['memory']
    first_models=[13,7,2,14,4,9,1,12,8,5,10,3,6,11,0]
    designs=sorted(caps,key=lambda t:(list(GROUPS).index(FOCUS[t.split('.')[-1]]),t))
    boards=list(BOARDS)
    laneorder=sorted(pins,key=lambda tb:(designs.index(tb[0]),boards.index(tb[1])))
    eligible={}
    active={}
    skipped={}
    estimates={}
    def settings(r):return dict(zip(axes,r))
    def canonical(t,b,r):return key(t,b,settings(r),set(),True)
    for t in designs:
        levels={a:LEVELS[a] if caps[t].get(a,True) else LEVELS[a][:1] for a in axes}
        if t not in NIC_TARGETS:levels['nic_mode']=['normal']
        recipes=[r for r in product(*(levels[a] for a in axes))
                 if (any(r[:-1]) or r[-1]!='normal') and (r[1]!='WithAutoCounterPrintf' or r[3])]
        active[t]=tuple(i for i,a in enumerate(axes) if len(levels[a])>1)
        typical=median([p['seconds'] for (target,b),p in pins.items() if target==t])
        for b in boards:
            pair=t,b
            if pair not in pins:
                if FOCUS[t.split('.')[-1]]=='compiler_gaps':continue
                skipped[t+'/'+b]='no successful input/board baseline within host capacity in inventory'
                continue
            estimates[pair]=math.ceil(1.22*max(typical,pins[pair]['seconds'])+4)
            eligible[pair]={r for r in recipes if canonical(t,b,r) not in banned}
            if not eligible[pair]:skipped[t+'/'+b]='no fresh effective recipes'
    serial=0
    selected=[]
    chosen=defaultdict(list)
    matched=[]
    @cache
    def proj(t,r):
        return frozenset(tuple((i,r[i]) for i in subset) for n in (2,3)
                         for subset in combinations(active[t],n))
    coverage={lane:set().union(*(proj(lane[0],r) for r in by_lane[lane])) for lane in pins}
    def add(lane,recipe,stage,control=None,axis=None):
        nonlocal serial
        t,b=lane
        info=pins[lane]
        cost=estimates[lane]
        if serial+cost>BUDGET: return False
        assert recipe in eligible[lane]
        s=settings(recipe)
        case=dict(target=t,platform=b,settings=s,variant='original')
        idx=len(selected)
        meta=info['meta']
        gain=proj(t,recipe)-coverage[lane]
        audit=info['audit'].copy()
        if not s['counter']:audit['counter_labels']=[]
        row=dict(next_batch_index=idx, batch_stage=stage, case=case,
            focus=FOCUS[t.split('.')[-1]],argv=command(compiler,idx,meta,case),
            execution='native_pinned_input',effective_profile=profile(b,s),
            compiler_sha256=digest,prerequisite_evidence=meta,estimate_seconds=cost,
            baseline_seconds=info['seconds'],audit=audit,
            physical_memory_check=dict(allocated_bytes=info['bytes'],max_physical_bytes=HOST_GIB[b]<<30),
            new_pairs=sum(len(g)==2 for g in gain),new_triples=sum(len(g)==3 for g in gain))
        row['baseline_board']=info.get('borrowed_from',b)
        if row['focus']=='compiler_gaps':
            row['baseline_board']=None
            row['baseline_seconds']=None
        row['platform_flags']=platform_flags(t,b)
        if control is not None:
            assert [a for a in axes if selected[control]['case']['settings'][a]!=s[a]]==[axis]
            row.update(compare_to=control,changed_axis=axis)
            matched.append((control,idx,axis))
        selected.append(row)
        eligible[lane].remove(recipe)
        coverage[lane].update(gain)
        chosen[lane].append((idx,recipe))
        serial+=cost
        return True
    # Only choose whole groups. Each recipe must be fresh on every
    # participating board, including the control side of a comparison.
    groups={}
    def peers(t):
        g=FOCUS[t.split('.')[-1]]
        if g=='compiler_gaps':return ['u250','f2']
        if g=='vcu118_gaps':return ['vcu118','u250','f2']
        if g=='vitis_gaps':return ['vitis','u250','f2']
        return boards
    def group(t,r,stage,reference=None,axis=None):
        lanes=groups[t]
        if serial+sum(estimates[l] for l in lanes)>BUDGET:return False
        start=len(selected)
        for lane in lanes:
            idx=chosen[lane][reference][0] if reference is not None else None
            assert add(lane,r,stage,idx,axis)
            selected[-1]['group_start']=start
        return True
    def common(t):
        return set.intersection(*(eligible[l] for l in groups[t]))
    for i,t in enumerate(designs):
        groups[t]=[(t,b) for b in peers(t) if (t,b) in pins]
        pool=common(t)
        assert pool,t
        family=FOCUS[t.split('.')[-1]]
        prefer=memory[first_models[i%14]]
        if family=='compiler_gaps':
            pool={r for r in pool if r[0]=='LBP32R32W' and not r[5] and not r[4]}
        if family=='control_capacity':
            pool={r for r in pool if r[0]=='FCFS16GBQuadRankLLC4MB'}
        if family=='vcu118_gaps':
            pool={r for r in pool if r[0].endswith('LLC4MB')}
        def rank(r):
            return (bool(r[0]),bool(r[1]),bool(r[5]),bool(r[2]),bool(r[4]),bool(r[3]),
                    r[0]==prefer,r[1]=='WithAutoCounter',r)
        assert group(t,max(pool,key=rank),'platform_match'),(t,serial)
    print('First round',len(selected),serial,flush=True)
    # Check distinct scheduler families on Vitis, F2 and U250 as well as
    # the multi-channel boundary on VCU118.
    for t in designs:
        if not caps[t]['memory'] or FOCUS[t.split('.')[-1]]=='compiler_gaps':continue
        g=FOCUS[t.split('.')[-1]]
        groups[t]=[(t,b) for b in dict.fromkeys(peers(t) if g in ('vcu118_gaps','control_capacity') else ['vitis',('u250','f2')[designs.index(t)%2]]) if (t,b) in pins]
        if g=='control_capacity':groups[t]=[(t,b) for b in ('vitis','vcu118','u250','f2')]
    for cycle in range(2):
        for t in sorted(designs,key=lambda t:FOCUS[t.split('.')[-1]] not in ('vcu118_gaps','control_capacity','vitis_gaps','instrumentation')):
            if not caps[t]['memory'] or FOCUS[t.split('.')[-1]]=='compiler_gaps':continue
            existing={timing_model(r[0]) for _,r in chosen[groups[t][0]]}
            pool=[r for r in common(t) if r[0] and timing_model(r[0]) not in existing]
            if not pool:continue
            first=chosen[groups[t][0]][0][1]
            def rank_alt(r):
                return (r[1:]==first[1:],bool(r[5]),bool(r[2]),bool(r[1]),bool(r[4]),
                        r[0].endswith('BankedLLC4MB'),r[0].endswith('LLC4MB'),r)
            group(t,max(pool,key=rank_alt),'scheduler_match')
    for t in designs:
        if not caps[t]['memory'] or FOCUS[t.split('.')[-1]]=='compiler_gaps':continue
        ref=chosen[groups[t][0]][0][1]
        for axis in ('counter','threading','asserts','ram'):
            k=axes.index(axis)
            pool=[p for p in common(t) if p[:k]==ref[:k] and p[k+1:]==ref[k+1:]]
            if pool and group(t,max(pool),'single_change',0,axis):break
    assert len({canonical(c['case']['target'],c['case']['platform'],options(c['case'])+(c['case']['settings']['nic_mode'],)) for c in selected})==len(selected)
    manifest=OUT/'cases.jsonl'
    with manifest.open('w') as stream:
        for row in selected: print(json.dumps(row,sort_keys=True),file=stream)
    def counts(fn):return dict(Counter(fn(x) for x in selected))
    summary=dict(status='prepared',case_count=len(selected),compiler=str(compiler),compiler_sha256=digest,
        manifest_sha256=matrix.digest(manifest),estimated_serial_seconds=serial,
        planning_seconds=BUDGET,wall_budget_seconds=WALL_LIMIT,
        platforms=sorted(set(x['case']['platform'] for x in selected)),
        targets=counts(lambda r:r['case']['target']),rows_by_platform=counts(lambda r:r['case']['platform']),
        stages=counts(lambda r:r['batch_stage']),families=counts(lambda r:r['focus']),
        changed_axes=dict(Counter(a for i,j,a in matched)),pairs=len(matched),
        options={a:counts(lambda r:r['case']['settings'][a] or 'default') for a in axes},
        memory_models=counts(lambda r:timing_model(r['case']['settings']['memory']) if r['audit']['fased_models'] else 'no_fased'),
        model_counts=counts(lambda r:r['audit']['fased_models']),
        new_pairs=sum(r['new_pairs'] for r in selected),new_triples=sum(r['new_triples'] for r in selected),
        alias_exclusions=alias_exclusions,target_platform_pairs=sum(bool(x) for x in chosen.values()),skipped=skipped,
        timing='Per case, 1.22 times the slower of the target median and the platform baseline plus 4s. Serial estimate only.',
        history=profiles['key_counts'],history_sha256=matrix.digest(OUT/'history.jsonl'))
    write(OUT/'summary.json',summary)
    print({k:v for k,v in summary.items() if k not in ('targets','skipped','compiler')})
if __name__=='__main__':
    run=OUT/'run'
    run.mkdir(exist_ok=True)
    with (run/'runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (run/'ledger.jsonl').exists():raise SystemExit('Existing run')
        main()

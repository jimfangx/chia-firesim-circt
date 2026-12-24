"""LLC controls and counter/threading interactions on fresh recipes."""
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
    assert matrix.digest(MAIN/'next-batch-20261213'/'replay'/digest/'goldengate-circt')==digest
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
    # The six counter recipes isolate counters vs off with both thread
    # states and compare CSV vs printf with print synthesis active.
    def regression(r):
        off = list(r)
        off[1] = ''
        plain = tuple(off)
        off[5] = ''
        unthreaded = list(r)
        unthreaded[5] = ''
        prints = list(r)
        prints[3] = 'WithPrintfSynthesis'
        printf = prints.copy()
        printf[1] = 'WithAutoCounterPrintf'
        return [(plain,0,'counter'), (tuple(unthreaded),0,'threading'),
                (tuple(off),1,'threading'), (tuple(prints),0,'prints'),
                (tuple(printf),4,'counter')]
    for i,lane in enumerate(laneorder):
        if not eligible[lane]:continue
        t,b=lane
        prefer=memory[first_models[i%14]]
        pool=eligible[lane]
        if caps[t]['memory']:
            pool={r for r in pool if (llc_variant(r[0]),)+r[1:] in eligible[lane]}
        if caps[t]['counter']:
            pool={r for r in pool if r[1]=='WithAutoCounter' and not r[3] and r[5]
                  and all(x in eligible[lane] for x,_,_ in regression(r))}
        def rank(r):
            return (bool(r[2]),bool(r[4]),bool(r[5]),r[0]==prefer,len(proj(t,r)-coverage[lane]),r)
        assert pool, lane
        assert add(lane,max(pool,key=rank),'stress')
    for lane in laneorder:
        if not chosen[lane] or not caps[lane[0]]['counter']:continue
        for recipe,reference,axis in regression(chosen[lane][0][1]):
            assert add(lane,recipe,'counter_thread_control',chosen[lane][reference][0],axis)
    for lane in laneorder:
        if not chosen[lane] or not caps[lane[0]]['memory']:continue
        idx,r=chosen[lane][0]
        assert add(lane,(llc_variant(r[0]),)+r[1:],'llc_control',idx,'memory')
    print('Stress, counter and LLC checks',len(selected),serial,flush=True)
    # Rotate the starting board by design to distribute additional controls.
    # Cover multicore designs and lanes without an LLC control first.
    def priority(lane):
        t,b=lane
        rotation=(boards.index(b)-3*designs.index(t))%len(boards)
        tier=0 if FOCUS[t.split('.')[-1]]=='chiplets_and_multicore' else 1 if not caps[t]['memory'] else 2
        return tier,rotation,t
    for lane in sorted(laneorder,key=priority):
        t,b=lane
        if not chosen[lane] or caps[t]['counter']: continue
        idx,r=chosen[lane][0]
        order=[a for a in ('threading','ram','asserts') if axes.index(a) in active[t]]
        j=0 if FOCUS[t.split('.')[-1]]=='chiplets_and_multicore' else (boards.index(b)+designs.index(t))%len(order)
        for axis in order[j:]+order[:j]:
            k=axes.index(axis)
            choices=[p for p in eligible[lane] if p[:k]==r[:k] and p[k+1:]==r[k+1:]]
            if choices:
                best=max(choices,key=lambda p:(len(proj(t,p)-coverage[lane]),p))
                add(lane,best,'single_change',idx,axis)
                break
    # Allocate remaining capacity in rounds, preferring new scheduler classes
    # and uncovered pairs/triples per target and platform.
    for cycle in range(10):
        added=0
        for j in range(len(laneorder)):
            lane=laneorder[(j+cycle*83)%len(laneorder)]
            t,b=lane
            if not eligible[lane] or serial+estimates[lane]>BUDGET:continue
            seen={timing_model(r[0]) for _,r in chosen[lane]}
            pref=memory[first_models[(j+cycle*5+3)%15]]
            def rank_more(r):
                gain=proj(t,r)-coverage[lane]
                return (timing_model(r[0]) not in seen,sum(len(g)==2 for g in gain),
                        len(gain),r[0]==pref,r[0].endswith('BankedLLC4MB'),r)
            recipe=max(eligible[lane],key=rank_more)
            if not (proj(t,recipe)-coverage[lane]):continue
            if add(lane,recipe,'interaction'):added+=1
        if not added:break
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

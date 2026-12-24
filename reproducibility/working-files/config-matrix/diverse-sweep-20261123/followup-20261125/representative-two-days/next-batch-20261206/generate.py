#!/usr/bin/env python3
"""Plan focused four-option and bridge coverage from completed FireSim ledgers."""
from collections import Counter, defaultdict
from functools import lru_cache
import heapq
from itertools import combinations, product
import json
import math
import os
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
MAIN = OUT.parent
PREVIOUS = MAIN.parent
ROOT = OUT.parents[5]
LOCAL = ROOT / '.local/config-matrix'
LAST = MAIN / 'next-batch-20261203'
QUEUE = PREVIOUS.parent / 'queue'
ARCHIVE = LOCAL / 'ledger-only-20261123'
CANONICAL = LOCAL / 'tacit-canonical-frontend-reproduction-20261123/inventory.json'
BOARD_FIT = OUT / 'frontend/inventory.json'
DMI = MAIN / 'failure-recovery-20261202/inventory.json'
TACIT_OBS = LOCAL / 'tacit-observer-inventory-20261123/inventory.json'
SPI_OBS = LOCAL / 'spi-cs-observer-20261122/inventory.json'
CTC = 'firechip.chip.CTCFireSimConfig'
SUPER = 'firechip.chip.SupernodeFireSimRocketConfig'
SINGLE = 'firechip.chip.FireSimCIRCTNICRocketConfig'
DUAL = 'firechip.chip.FireSimCIRCTTwoNICRocketConfig'
CHECKPOINT = 'chipyard.dmiCospikeCheckpointingRocketConfig'
TACIT_R = 'chipyard.TacitRocketConfig'
TACIT_S = 'chipyard.TacitShuttleConfig'
SPI = 'chipyard.SmallSPIFlashRocketConfig'
BOOM = 'chipyard.SmallBoomV4Config'
SMALL = {'corigin', 'nitefury', 'vcu118'}
HOST_BYTES = dict(corigin=8 << 30, nitefury=1 << 30, vcu118=4 << 30,
                  f1=64 << 30, f2=64 << 30, u200=16 << 30, u250=16 << 30,
                  u280=16 << 30, v80=32 << 30)
FAMILIES = {'Tacit': (TACIT_R, TACIT_S), 'SPI/BOOM': (SPI, BOOM)}
QUARTETS = [
    ('memory', 'ram', 'threading', 'ila'),
    ('memory', 'counter', 'ram', 'threading'),
    ('memory', 'counter', 'asserts', 'prints'),
    ('counter', 'asserts', 'prints', 'ila'),
    ('memory', 'counter', 'ila', 'threading'),
]
PLANNING_SECONDS = 44 * 3600
WALL_SECONDS = 48 * 3600
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
from matrix import digest, input_identity


def read(path):
    return json.loads(path.read_text())


def lines(path):
    with path.open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def p95(values):
    values = sorted(values)
    return values[math.ceil(0.95 * len(values)) - 1]


def main():
    inv = read(CANONICAL)
    axes = list(inv['axes'])
    levels = inv['axes']
    shells = {p: v for p, v in sorted(inv['platforms'].items()) if p != 'vitis'}
    defaults = {axis: values[0] for axis, values in levels.items()}
    blank = tuple(defaults.values())
    families = {t: f for f, ts in FAMILIES.items() for t in ts}
    relevant = set(families) | {CTC, SUPER, SINGLE, DUAL, CHECKPOINT}
    previous_summary = read(MAIN / 'summary.json')
    compiler = ROOT / previous_summary['compiler']
    assert digest(compiler) == previous_summary['compiler_sha256']
    exclusions = read(MAIN / 'already-tested-exclusions.json')
    deny = {*exclusions['exclude_observed_interface_group_members'],
            *exclusions['source_compositions_checked_separately']['bare_base_config_names']}
    deny_names = set(exclusions['exclude_short_names'])
    evidence_files = {MAIN / 'summary.json', MAIN / 'already-tested-exclusions.json',
                      CANONICAL, BOARD_FIT, DMI, TACIT_OBS, SPI_OBS}
    attempted = set()
    passed_profiles = defaultdict(set)
    timing = defaultdict(list)
    timing_by_target = defaultdict(list)

    def key(case):
        target, platform, settings = case['target'], case['platform'], case['settings']
        if target not in relevant or platform not in shells:
            return None
        return target, platform, tuple(settings[name] for name in axes)

    def observe(case, is_compile, seconds=None):
        ident = key(case)
        if ident is None or any(value not in levels[axis] for axis, value in zip(axes, ident[2])):
            return
        attempted.add(ident)
        t, p, o = ident
        if is_compile and t in families:
            passed_profiles[p,families[t]].add(o)
        if is_compile and isinstance(seconds, (int, float)) and seconds > 0:
            timing[t,p].append(seconds)
            timing_by_target[t].append(seconds)

    # Every attempted logical row in the earlier representative manifests is
    # reserved. Only terminal product receipts contribute coverage or timing.
    for folder in (MAIN, LAST):
        manifest = folder / 'cases.jsonl'
        journal = folder / 'run/ledger.jsonl'
        evidence_files.update((manifest, journal))
        rows = list(lines(manifest))
        terminals = {r['index']:r for r in lines(journal) if r['event']=='terminal'}
        assert len(rows) == len(terminals)
        for i, r in terminals.items():
            observe(rows[i]['case'], r['status'] in ('audited', 'compiled'), r.get('elapsed_seconds'))

    # Include the two audited archival ledgers and the actual attempt journal.
    # Earlier archival collateral alone blocks duplicates but does not add
    # coverage to the four-way projection.
    for rel in ('historical-native-purge.jsonl','retired-products-purge.jsonl','audited-purge.jsonl'):
        path = ARCHIVE / rel
        evidence_files.add(path)
        for case in lines(path):
            if 'settings' in case:
                observe(case, False)
    queue_results = QUEUE / 'results.jsonl'
    queue_audit = QUEUE / 'effective-option-audit.jsonl'
    evidence_files.update((queue_results, queue_audit))
    for e in lines(queue_results):
        if e['event']=='terminal':
            observe(e['case'], False)
    for e in lines(queue_audit):
        observe(e, e['status']=='passed')
    repaired = PREVIOUS / 'verified-followup-cases.json'
    evidence_files.add(repaired)
    for r in read(repaired):
        case = r['case']
        if case['target'] not in families or case['platform'] not in shells or r.get('native_flag'):
            continue
        receipt = Path(r['followup_receipt'])
        result = read(receipt)
        assert (result['case_id']==r['case_id'] and result['returncode']==0
                and result['products'] and not result.get('activation_error'))
        counter = result.get('activation',{}).get('counter',{})
        if case['settings']['counter']:
            assert counter['expected_labels'] and not counter['missing_labels']
        evidence_files.add(receipt)
        observe(case, True)

    # The local receipt tree also contains native passes outside the ledgers
    # (such as the fixed F2 gates). Scan receipts while pruning bulky products.
    receipt_files = 0
    for folder, dirs, files in os.walk(LOCAL):
        dirs[:] = [d for d in dirs if d not in {'candidate','inputs','native','__pycache__','classes','target','.git'}]
        path = Path(folder)
        if path.parent.name!='rows' or 'result.json' not in files:
            continue
        try:
            e = read(path/'result.json')
        except (OSError, ValueError):
            continue
        if 'settings' in e and e.get('target') in relevant:
            observe(e, False)
            receipt_files += 1

    recipes = list(product(*(levels[a] for a in axes)))
    indexes = {a:i for i,a in enumerate(axes)}
    signatures = [(slot, values) for slot, group in enumerate(QUARTETS)
                  for values in product(*(levels[a] for a in group))]
    bits = {sig:1<<i for i,sig in enumerate(signatures)}
    masks = [sum(bits[(j,v)] for j,v in signatures if j==slot) for slot in range(len(QUARTETS))]
    required = sum(masks[:4])
    total = sum(masks)
    def profile_mask(option):
        return sum(bits[slot,tuple(option[indexes[a]] for a in group)] for slot, group in enumerate(QUARTETS))

    tm = {o:profile_mask(o) for o in recipes}
    before = defaultdict(int)
    prior_triples = {}
    for group, profiles in passed_profiles.items():
        prior_triples[group] = len({triple for o in profiles for triple in combinations(enumerate(o), 3)})
        for o in profiles:
            before[group] |= tm[o]
    assert set(prior_triples.values())=={2840} and len(prior_triples)==len(shells)*len(FAMILIES)
    proof = before.copy()
    rows = []
    selected = set()
    historical = set(attempted)
    by_target = Counter()
    serial = 0

    cache_index = {}
    for e in read(MAIN / 'input-cache.json')['copy_before_run']:
        p = ROOT / e['destination']
        cache_index[e['target'],p.parent.parent.name] = p
    # DMI uses its repaired adapter/inventory and exact successful cache.
    for parent in (LAST / 'run/chipyard').iterdir():
        for path in (parent/'inputs').glob('*/result.json'):
            r = read(path)
            if r.get('target') == CHECKPOINT and r['status']=='elaborated':
                cache_index[CHECKPOINT,DMI.parent.name] = path.parent
    for path in (BOARD_FIT.parent/'inputs').glob('*/result.json'):
        r = read(path)
        assert r['status']=='elaborated' and r['board_fit']
        cache_index[r['target'], BOARD_FIT.parent.name] = path.parent
    assert all((t, BOARD_FIT.parent.name) in cache_index for t in (CTC,SUPER,SINGLE,DUAL))

    @lru_cache(None)
    def input_evidence(target, inventory):
        manifest = read(inventory)
        spec = next(t for t in manifest['targets'] if t['name']==target)
        key = input_identity(manifest,spec)
        cached = cache_index.get((target,inventory.parent.name))
        evidence = {'inventory_sha256':digest(inventory), 'frontend_sha256':manifest['frontend_sha256'],
                    'input_key':key,'compose':spec['configs']}
        assert cached is not None and key==cached.name
        entry = read(cached/'result.json')
        assert entry['target']==target and entry['status']=='elaborated'
        assert entry['configs']==spec['configs']
        for name, sha in entry['products'].items():
            assert digest(cached/name)==sha, cached/name
        evidence.update(cache_source=str(cached), input_sha256=entry['products'],
                        input_receipt_sha256=digest(cached/'result.json'))
        if entry.get('board_fit'):
            evidence['board_fit'] = entry['board_fit']
        return evidence

    @lru_cache(None)
    def fased_capacity(cache_source):
        annotation = read(Path(cache_source)/'FireSim.anno.json')
        regions = {}
        for a in annotation:
            if a.get('widgetClass')!='midas.models.FASEDMemoryTimingModel':
                continue
            key = a['widgetConstructorKey']
            n = key['memoryRegionName']
            addresses = key['axi4Edge']['address']
            lo, hi = regions.get(n,(1<<62,-1))
            regions[n] = (min(lo,*(x['base'] for x in addresses)),
                          max(hi,*(x['base']|x['mask'] for x in addresses)))
        return sum((hi-lo+4096)//4096*4096 for lo,hi in regions.values()), len(regions)

    @lru_cache(None)
    def ctime(t,p):
        data = timing[t,p] or timing_by_target[t]
        assert data, (t,p)
        return max(15,math.ceil(1.18*p95(data)+4))

    def admissible(t,p,o,variant='original'):
        return (t,p,o,variant) not in selected and (variant!='original' or (t,p,o) not in historical)

    intent = {
        CTC: ['CTC RTL encoder/decoder and queue instances', 'CTC driver constructor and RX/TX indices'],
        SUPER: ['four BlockDev engines/banks', 'four distinct driver constructors and disjoint MMIO maps',
                'four separate FASED backing regions'],
        CHECKPOINT: ['five live DebugROB request fields in the PeekPoke driver and the 774-bit pop_trace response'],
    }
    labels = read(TACIT_OBS.parent/'observer-selection.json')['targets']
    counter_labels = {e['target']:[a['label'] for a in e['selected_event_annotations']] for e in labels}
    counter_labels[SPI] = ['configmatrix_spi_cs_high_periph_cycles']
    evidence_files.add(TACIT_OBS.parent/'observer-selection.json')

    def add(target, shell, o, stage, inventory, variant='original', family=None, gain=None):
        nonlocal serial
        assert target not in deny and target.split('.')[-1] not in deny_names
        assert admissible(target,shell,o,variant)
        selected.add((target,shell,o,variant))
        by_target[target] += 1
        index = len(rows)
        settings = dict(zip(axes,o))
        profile = '_'.join([settings[a] for a in axes if a!='nic_mode' and settings[a]]+[shells[shell]])
        options = ['verify resolved compiler profile', 'hash production RTL and host driver collateral']
        if settings['counter']:
            assert target in counter_labels
            options.append('check selected original event labels in AutoCounter CSV or synthesized printf')
        if target in (SINGLE, DUAL):
            count = 1 if target==SINGLE else 2
            if settings['nic_mode']=='normal':
                options.append(f'{count} live SimpleNIC instances with matching normal driver constructors and distinct RX/TX stream indices')
            else:
                options.append(f'{count} hardware loopbacks with matching loopback drivers, disabled CPU queues and done MMIO')
        options += intent.get(target,[])
        evidence = input_evidence(target,inventory)
        allocated, regions = fased_capacity(evidence['cache_source'])
        assert allocated<=HOST_BYTES[shell], (target,shell,allocated)
        capacity = dict(allocated_bytes=allocated, max_physical_bytes=HOST_BYTES[shell],
                        distinct_fased_regions=regions)
        if variant!='original':
            assert allocated==1<<30 and regions==(4 if target==SUPER else 1)
            capacity['bytes_per_region'] = allocated//regions
        duration = ctime(target,shell)
        if variant!='original':
            duration = max(duration, 300 if target==SUPER else 60)
        serial += duration
        cmd = [str(Path(sys.executable).resolve()),str(ROOT/'automation/config_matrix/chipyard_matrix.py'),
               'run','--inventory',str(inventory),'--compiler',str(compiler),
               '--output',str(OUT/'run'/'inventories'/inventory.parent.name),
               '--target',target,'--platform',shell,'--baseline','--jobs','1']
        for a,v in settings.items():
            cmd.extend(('--axis',a+'='+v))
        row = dict(next_batch_index=index,batch_stage=stage,phase=stage,estimate_seconds=duration,
                   execution='chipyard_matrix',argv=cmd,
                   case=dict(target=target,platform=shell,settings=settings,variant=variant),
                   compiler_sha256=previous_summary['compiler_sha256'],effective_profile=profile,
                   prerequisite_evidence=evidence,physical_memory_check=capacity,
                   audit=dict(checks=options, counter_labels=counter_labels.get(target,[])
                              if settings['counter'] else [],retain_receipt_before_cleanup=True))
        if family:
            row.update(option_family=family,new_four_way_obligations={
                '/'.join(QART): (gain&masks[i]).bit_count() for i,QART in enumerate(QUARTETS)
                if gain&masks[i]})
        rows.append(row)

    def options(**kwargs):
        return tuple(kwargs.get(a,defaults[a]) for a in axes)

    ctc_profiles = [options(), options(asserts='WithSynthAsserts', ram='WithMultiCycleRamModels',
                                       threading='WithModelMultiThreading',ila='WithAutoILA_ILADepth2048')]
    super_profiles = [options(), options(memory='LBP32R32W',ram='WithMultiCycleRamModels',
                                         threading='WithModelMultiThreading',ila='WithAutoILA_ILADepth4096')]
    dmi_profiles = [options(asserts='WithSynthAsserts',ila='WithAutoILA_ILADepth1024'),
                    options(memory='FRFCFS8GBQuadRankLLC4MB',ram='WithMultiCycleRamModels',
                            threading='WithModelMultiThreading',ila='WithAutoILA_ILADepth4096')]
    for p in shells:
        for o in ctc_profiles if p in SMALL else ctc_profiles[1:]:
            v = 'board-fit-1gib' if p in SMALL else 'original'
            if admissible(CTC,p,o,v):
                add(CTC,p,o,'ctc_bridge',BOARD_FIT if p in SMALL else CANONICAL,v)
        for o in super_profiles if p not in {'f1','f2','v80'} else super_profiles[1:]:
            compact = p not in {'f1','f2','v80'}
            v = 'board-fit-4x256mib' if compact else 'original'
            if admissible(SUPER,p,o,v):
                add(SUPER,p,o,'multiple_block_devices',BOARD_FIT if compact else CANONICAL,v)
        for t in (SINGLE,DUAL):
            for mode in levels['nic_mode']:
                o = options(nic_mode=mode,memory='LBP32R32W',ram='WithMultiCycleRamModels',
                            threading='WithModelMultiThreading',ila='WithAutoILA_ILADepth4096')
                v = 'board-fit-1gib' if p in SMALL else 'original'
                if admissible(t,p,o,v):
                    add(t,p,o,'live_nic',BOARD_FIT if p in SMALL else CANONICAL,v)
        for o in dmi_profiles:
            if admissible(CHECKPOINT,p,o):
                add(CHECKPOINT,p,o,'dmi_debugrob',DMI)

    def choice(p,f,o):
        ts = FAMILIES[f]
        if o[indexes['counter']] and f=='SPI/BOOM':
            ts = (SPI,)
        # Balance the Tacit representatives. Keep some no-counter SPI-family
        # rows on BOOM, which has no original selected-event input recipe.
        ts = sorted(ts,key=lambda t:(by_target[t]*(3 if t==BOOM else 1),ctime(t,p),t))
        return next((t for t in ts if admissible(t,p,o)),None)

    # Greedy coverage within each board/family, interleaved so the final
    # optional stage doesn't exhaust the budget on the first platforms.
    order = [(p,f) for p in shells for f in FAMILIES]
    def run_cover(focus):
        for group in order:
            p,f = group
            heap = []
            for o in recipes:
                if choice(p,f,o) is None:
                    continue
                missing = tm[o]&focus&~proof[group]
                if missing:
                    heapq.heappush(heap,(-missing.bit_count(),-((tm[o]&total&~proof[group]).bit_count()),o))
            yield group,heap
    for focus,stage in [(required,'focused_four_way'),(masks[-1],'memory_counter_ila_threading')]:
        heaps = dict(run_cover(focus))
        while serial < PLANNING_SECONDS and any(heaps.values()):
            progress = False
            for group in order:
                p,f = group
                heap = heaps[group]
                while heap:
                    n,g,o = heapq.heappop(heap)
                    t = choice(p,f,o)
                    missing = tm[o]&focus&~proof[group]
                    gain = tm[o]&total&~proof[group]
                    if t is None or not missing or serial+ctime(t,p)>PLANNING_SECONDS:
                        continue
                    if (-n,-g)!=(missing.bit_count(),gain.bit_count()):
                        heapq.heappush(heap,(-missing.bit_count(),-gain.bit_count(),o))
                        continue
                    inventory = (TACIT_OBS if t in (TACIT_R,TACIT_S) else SPI_OBS) if o[indexes['counter']] else CANONICAL
                    add(t,p,o,stage,inventory,family=f,gain=gain)
                    proof[group] |= tm[o]
                    progress = True
                    break
            if not progress:
                break

    assert len(selected)==len(rows)
    assert not ({(t,p,o) for t,p,o,v in selected if v=='original'} & historical)
    assert serial <= PLANNING_SECONDS
    assert all(proof[g]&required == required for g in order)
    caches = {}
    for r in rows:
        meta = r['prerequisite_evidence']
        argv = r['argv']
        destination = Path(argv[argv.index('--output')+1])/'inputs'/meta['input_key']
        caches[destination] = meta
    for destination, meta in caches.items():
        source = Path(meta['cache_source'])
        destination.mkdir(parents=True, exist_ok=True)
        for name, sha in {**meta['input_sha256'], 'result.json':meta['input_receipt_sha256']}.items():
            dest = destination/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                os.link(source/name,dest)
            assert dest.samefile(source/name) or digest(dest)==sha
    phases = defaultdict(lambda: {'cases':0,'estimated_seconds':0})
    for r in rows:
        phase = phases[r['batch_stage']]
        phase['cases'] += 1
        phase['estimated_seconds'] += r['estimate_seconds']
    by_four_way = []
    for i,axis_group in enumerate(QUARTETS):
        expected = masks[i].bit_count()*len(order)
        by_four_way.append({'axes':axis_group,'combinations_per_platform_and_family':masks[i].bit_count(),
                            'obligations':expected,
                            'previous_compile_coverage':sum((before[g]&masks[i]).bit_count() for g in order),
                            'projected_compile_coverage_if_all_pass':sum((proof[g]&masks[i]).bit_count() for g in order),
                            'by_platform_family':[{'platform':p,'family':f,'before':(before[p,f]&masks[i]).bit_count(),
                                                   'projected':(proof[p,f]&masks[i]).bit_count()} for p,f in order]})
    summary = dict(status='prepared',case_count=len(rows),estimated_serial_seconds=serial,
                   wall_budget_seconds=WALL_SECONDS,planning_seconds=PLANNING_SECONDS,
                   compiler=str(compiler),compiler_sha256=previous_summary['compiler_sha256'],
                   phases=phases,platforms=list(shells),targets=by_target,four_way_coverage=by_four_way,
                   prior_three_option_combinations_per_platform_and_family=2840,
                   exclusion_audit={'historical_logical_keys_checked':len(historical),'live_tree_receipts_checked':receipt_files,
                                    'duplicate_original_rows':0,'excluded_design_rows':0,'vitis_rows':0},
                   prerequisites={'board_fit_frontend':str(BOARD_FIT),'board_fit_inputs':'Elaborated and checked for exact memory spans and bridge counts.',
                                  'ready_input_caches':len(caches),
                                  'runner_contract':'Verify pinned input hashes, audit row collateral, write terminal ledger, then clean workspaces.'},
                   history_sources={str(p.relative_to(ROOT)):digest(p) for p in sorted(evidence_files)},
                   timing_basis='1.18 × measured per-design/per-board p95 plus 4 s, with target fallback and floors for the warm board-fit inputs.',
                   scope='FireSim compiler and generated collateral, before Vivado. Estimates are for a single worker.',
                   known_omissions=['Vitis','board runtime and bitstreams','other four-way interactions and five-way interactions',
                                    'capacity-incompatible full-size designs on smaller boards'],
                   status_of_coverage='Historical coverage is compiled profile evidence. Planned rows also require the listed applicable artifact audits.')
    with (OUT/'cases.jsonl').open('w') as stream:
        for r in rows:
            stream.write(json.dumps(r,sort_keys=True)+'\n')
    summary['manifest_sha256'] = digest(OUT/'cases.jsonl')
    write(OUT/'summary.json',summary)
    print(len(rows),serial,dict(phases))
    for g in by_four_way:
        print(g['axes'],g['previous_compile_coverage'],g['projected_compile_coverage_if_all_pass'],g['obligations'])


if __name__=='__main__':
    main()

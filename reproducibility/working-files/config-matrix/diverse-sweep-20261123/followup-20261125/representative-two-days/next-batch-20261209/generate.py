#!/usr/bin/env python3
"""Prepare the next pre-Vivado platform and FireSim option coverage batch."""
from collections import Counter, defaultdict
from functools import cache
import heapq
import importlib.util
import json
from itertools import combinations, product
import math
import os
from pathlib import Path

OUT = Path(__file__).resolve().parent
PAST = OUT.with_name('next-batch-20261206')
spec = importlib.util.spec_from_file_location("previous_batch", PAST / "generate.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

ROOT = old.ROOT
BUDGET = 44 * 3600
WALL_LIMIT = 48 * 3600
read, lines, write, sha = old.read, old.lines, old.write, old.digest


def main():
    summary = read(PAST / 'summary.json')
    inv = read(old.CANONICAL)
    levels = inv['axes']
    axes = tuple(a for a in levels if a != 'nic_mode')
    defaults = {a: v[0] for a, v in levels.items()}
    boards = summary['platforms']
    family = {t: f for f, ts in old.FAMILIES.items() for t in ts}
    nics = (old.SINGLE, old.DUAL)
    bridge_targets = (old.CTC, old.SUPER, old.CHECKPOINT, *nics)
    targets = set(family) | set(bridge_targets)
    input_history = {PAST / 'summary.json', old.CANONICAL, old.MAIN / 'already-tested-exclusions.json'}
    compiler = Path(summary['compiler'])
    assert sha(compiler) == summary['compiler_sha256']
    exclusions = read(old.MAIN / 'already-tested-exclusions.json')
    assert targets.isdisjoint(exclusions['exclude_observed_interface_group_members'])
    assert targets.isdisjoint(exclusions['source_compositions_checked_separately']['bare_base_config_names'])
    assert {name.split('.')[-1] for name in targets}.isdisjoint(exclusions['exclude_short_names'])
    assert 'vitis' not in boards

    def key(case):
        t, p, s = case['target'], case['platform'], case['settings']
        return t, p, tuple(s.get(a, defaults[a]) for a in axes), (
            s.get('nic_mode', 'normal') if t in nics else None)

    attempted = set()
    passed = defaultdict(set)
    timings = defaultdict(list)
    fallback = defaultdict(list)

    def observe(case, compiled=False, seconds=None):
        t, p = case['target'], case['platform']
        if t not in targets or p not in boards:
            return
        k = key(case)
        attempted.add(k)
        if compiled and t in family and all(v in levels[a] for a, v in zip(axes, k[2])):
            passed[p, family[t]].add(k[2])
        if compiled and seconds and seconds > 0:
            timings[t, p].append(seconds)
            fallback[t].append(seconds)

    for folder in (old.MAIN, old.LAST, PAST):
        plan, ledger = folder / 'cases.jsonl', folder / 'run/ledger.jsonl'
        input_history.update((plan, ledger))
        rows = list(lines(plan))
        events = {e['index']: e for e in lines(ledger) if e['event'] == 'terminal'}
        assert set(events) == set(range(len(rows)))
        for i, e in events.items():
            observe(rows[i]['case'], e['status'] in ('audited', 'compiled'), e.get('elapsed_seconds'))

    resolution_path = PAST / 'vcu118-recovery/case-resolutions.json'
    input_history.add(resolution_path)
    recovered = read(resolution_path)
    assert recovered['unresolved'] == 0 and recovered['compiler_sha256'] == summary['compiler_sha256']
    for e in recovered['cases']:
        receipt = Path(e['audited_replay'])
        assert sha(receipt) == e['audited_replay_sha256'] and read(receipt)['status'] == 'audited'
        input_history.add(receipt)
        observe(e['case'], True, e['seconds'])

    for name in ('historical-native-purge.jsonl', 'retired-products-purge.jsonl', 'audited-purge.jsonl'):
        path = old.ARCHIVE / name
        input_history.add(path)
        for e in lines(path):
            if 'settings' in e:
                observe(e)
    for name in ('results.jsonl', 'effective-option-audit.jsonl'):
        path = old.QUEUE / name
        input_history.add(path)
        for e in lines(path):
            if name == 'effective-option-audit.jsonl':
                observe(e, e['status'] == 'passed')
            elif e['event'] == 'terminal':
                observe(e['case'])
    followups = old.PREVIOUS / 'verified-followup-cases.json'
    input_history.add(followups)
    for e in read(followups):
        if e['case']['target'] in family and e['case']['platform'] in boards and not e.get('native_flag'):
            path = Path(e['followup_receipt'])
            proof = read(path)
            assert proof['case_id'] == e['case_id'] and proof['returncode'] == 0 and proof['products']
            assert not proof.get('activation_error')
            input_history.add(path)
            observe(e['case'], True)

    checked_receipts = 0
    for folder, dirs, files in os.walk(old.LOCAL):
        dirs[:] = [d for d in dirs if d not in {'candidate', 'inputs', 'native', '__pycache__', 'classes', 'target', '.git'}]
        path = Path(folder)
        if path.parent.name == 'rows' and 'result.json' in files:
            e = read(path / 'result.json')
            if 'settings' in e and e.get('target') in targets:
                observe(e)
                checked_receipts += 1
    history = attempted.copy()

    previous = list(lines(PAST / 'cases.jsonl'))
    reference_inputs = {}
    for r in previous:
        c = r['case']
        k = c['target'], c['variant'], bool(c['settings']['counter'])
        reference_inputs[k] = r['prerequisite_evidence']
    generation = old.MAIN / 'failure-recovery-20261202/dmi-backend-contract/generation.json'
    input_history.add(generation)
    endpoints = read(generation)['metadata']['endpoints']
    observer = old.TACIT_OBS.parent / 'observer-selection.json'
    input_history.add(observer)
    labels = {e['target']: [a['label'] for a in e['selected_event_annotations']] for e in read(observer)['targets']}
    labels[old.SPI] = ['configmatrix_spi_cs_high_periph_cycles']

    @cache
    def pinned_input(target, variant, counters):
        meta = reference_inputs[target, variant, counters]
        input_source = Path(meta['cache_source'])
        dest = OUT / 'run/inputs' / meta['input_key']
        pinned = {**meta['input_sha256'], 'result.json': meta['input_receipt_sha256']}
        dest.mkdir(parents=True, exist_ok=True)
        for name, expected in pinned.items():
            source = input_source / name
            assert sha(source) == expected
            if not (dest / name).exists():
                os.link(source, dest / name)
            assert (dest / name).samefile(source) or sha(dest / name) == expected
        annotations = read(dest / 'FireSim.anno.json')
        widgets = Counter(a.get('widgetClass','').split('.')[-1] for a in annotations)
        regions = defaultdict(list)
        for a in annotations:
            if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel':
                m = a['widgetConstructorKey']
                regions[m['memoryRegionName']].extend(m['axi4Edge']['address'])
        total = sum((max(a['base'] | a['mask'] for a in pool) - min(a['base'] for a in pool) + 4096)
                    // 4096 * 4096 for pool in regions.values())
        assert widgets['SimpleNICBridgeModule'] == (nics.index(target) + 1 if target in nics else 0)
        return dict(meta, cache_directory=str(dest)), widgets, total, sorted(regions)

    @cache
    def estimate(t, p):
        source = timings[t, p] or fallback[t]
        assert source
        return math.ceil(1.18 * old.p95(source) + 4)

    planned = []
    used = Counter()
    serial = 0

    def add(target, board, settings, stage, variant='original', gained=None):
        nonlocal serial
        case = dict(target=target, platform=board, settings={**defaults, **settings}, variant=variant)
        settings = case['settings']
        identity = key(case)
        assert identity not in attempted, identity
        meta, widgets, allocated, regions = pinned_input(target, variant, bool(settings['counter']))
        assert allocated <= old.HOST_BYTES[board], (target, board, allocated)
        assert widgets['FASEDMemoryTimingModel'] == len(regions)
        if variant != 'original':
            assert allocated == 1 << 30
        duration = estimate(target, board)
        if serial + duration > BUDGET:
            return False
        idx = len(planned)
        profile = '_'.join([settings[a] for a in axes if settings[a]] + [inv['platforms'][board]])
        input_dir = Path(meta['cache_directory'])
        output = OUT / 'run' / f'case-{idx:05d}' / 'candidate'
        args = [str(compiler), str(input_dir/'FireSim.fir'), '--annotation-file', str(input_dir/'FireSim.anno.json'),
                '--output-dir', str(output), '--compile-baseline', '--platform-config', profile,
                '--nic-mode='+settings['nic_mode'], '--output-filename-base', 'FireSim-generated']
        id_reuse = target == old.SUPER and board == 'vcu118'
        if id_reuse:
            args.append('--host-memory-id-reuse=4,8')
        audit = dict(fased_models=widgets['FASEDMemoryTimingModel'], fased_regions=regions,
                     counter_labels=labels[target] if settings['counter'] else [],
                     nic_widgets=widgets['SimpleNICBridgeModule'],
                     ctc_widgets=widgets['CTCBridgeModule'] if target == old.CTC else 0,
                     blockdev_widgets=widgets['BlockDevBridgeModule'] if target == old.SUPER else 0,
                     debugrob_endpoints=endpoints if target == old.CHECKPOINT else [],
                     host_id_reuse={'id_bits': 4, 'max_flight': 8, 'physical_id_bits': 6} if id_reuse else None)
        planned.append(dict(next_batch_index=idx, batch_stage=stage, case=case, argv=args,
                            execution='native_pinned_input', effective_profile=profile,
                            compiler_sha256=summary['compiler_sha256'], prerequisite_evidence=meta,
                            estimate_seconds=duration, audit=audit,
                            physical_memory_check={'allocated_bytes':allocated, 'max_physical_bytes':old.HOST_BYTES[board]},
                            option_family=family.get(target), new_four_way_obligations=gained or {}))
        serial += duration
        attempted.add(identity)
        used[target] += 1
        return True

    for board in boards:
        for target, stage in ((old.CTC,'ctc'),(old.SUPER,'multiple_block_devices'),(old.CHECKPOINT,'debugrob')):
            compact = ((target == old.SUPER and board not in {'f1','f2','v80'}) or
                       (target == old.CTC and board in old.SMALL))
            variant = ('board-fit-4x256mib' if target == old.SUPER else 'board-fit-1gib') if compact else 'original'
            for memory in ('FCFS8GBQuadRankLLC4MB', 'FRFCFS8GBQuadRank', 'FRFCFS16GBQuadRank'):
                s = dict(memory=memory, asserts='WithSynthAsserts', ram='WithMultiCycleRamModels',
                         ila='WithAutoILA_ILADepth8192')
                if key(dict(target=target, platform=board, settings=s)) not in attempted:
                    assert add(target, board, s, stage, variant)
                    break
            else:
                raise RuntimeError(f'No fresh bridge profile for {target} on {board}')

    # Pair both modes on the same live design and profile. Alternate NIC counts
    # over the memory settings and boards to cover both single and dual NICs.
    for bi, board in enumerate(boards):
        variant = 'board-fit-1gib' if board in old.SMALL else 'original'
        for mi, memory in enumerate(levels['memory']):
            preferred = nics[(bi+mi)%2]
            for target in (preferred, nics[1-nics.index(preferred)]):
                for ila in ('WithAutoILA_ILADepth1024', 'WithAutoILA_ILADepth16384', 'WithAutoILA_ILADepth2048'):
                    settings = [dict(memory=memory, threading='WithModelMultiThreading', ila=ila, nic_mode=mode)
                                for mode in levels['nic_mode']]
                    if all(key(dict(target=target,platform=board,settings=s)) not in attempted for s in settings):
                        for s in settings:
                            assert add(target, board, s, 'live_nic_memory_modes', variant)
                        break
                else:
                    continue
                break
            else:
                raise RuntimeError(f'No fresh paired NIC profile for {memory} on {board}')

    groups = list(combinations(range(len(axes)), 4))
    axis_names = [tuple(axes[i] for i in group) for group in groups]
    priority = axis_names.index(tuple(a for a in axes if a in old.QUARTETS[-1]))
    bits = {}
    masks = []
    offset = 0
    for j, g in enumerate(groups):
        values = list(product(*(levels[axes[i]] for i in g)))
        for v in values:
            bits[j, v] = 1 << offset
            offset += 1
        masks.append(sum(bits[j, v] for v in values))
    recipes = list(product(*(levels[a] for a in axes)))
    option_masks = {o: sum(bits[j, tuple(o[i] for i in g)] for j, g in enumerate(groups)) for o in recipes}
    order = [(p, f) for p in boards for f in old.FAMILIES]
    before = {}
    for group in order:
        covered = 0
        for o in passed[group]:
            covered |= option_masks[o]
        before[group] = covered
        assert len({triple for o in passed[group] for triple in combinations(enumerate(o), 3)}) == sum(
            math.prod(len(levels[a]) for a in trio) for trio in combinations(axes, 3))

    coverage = before.copy()
    def design(board, f, option):
        choices = old.FAMILIES[f]
        if f == 'SPI/BOOM' and option[axes.index('counter')]:
            choices = (old.SPI,)
        choices = [t for t in choices if (t, board, option, None) not in attempted]
        if choices:
            return min(choices, key=lambda t: (used[t] * (3 if t == old.BOOM else 1), estimate(t,board),t))
        return None

    for mask, stage in ((masks[priority],'finish_memory_counter_ila_threading'), (sum(masks),'remaining_four_way')):
        heaps = {}
        for p, f in order:
            g = p, f
            missing = mask & ~coverage[g]
            heaps[g] = [(-(m & missing).bit_count(), -(m & ~coverage[g]).bit_count(), o)
                        for o,m in option_masks.items() if m & missing and design(p,f,o)]
            heapq.heapify(heaps[g])
        while any(heaps.values()) and serial < BUDGET:
            keeps_going = False
            for p,f in order:
                group = p,f
                heap = heaps[group]
                while heap:
                    gain, tie, option = heapq.heappop(heap)
                    new = option_masks[option] & ~coverage[group]
                    primary = new & mask
                    target = design(p,f,option)
                    if not target or not primary or serial + estimate(target,p) > BUDGET:
                        continue
                    rank = -primary.bit_count(), -new.bit_count()
                    if (gain,tie) != rank:
                        heapq.heappush(heap, (*rank,option))
                        continue
                    gains = {'/'.join(names): 1 for names, section in zip(axis_names, masks) if new & section}
                    assert add(target,p,dict(zip(axes,option)),stage,gained=gains)
                    coverage[group] |= option_masks[option]
                    keeps_going = True
                    break
            if not keeps_going:
                break

    assert all(coverage[g] & masks[priority] == masks[priority] for g in order)
    assert len(attempted - history) == len(planned)
    phases = {phase: {'cases':len(subset), 'estimated_seconds':sum(r['estimate_seconds'] for r in subset)}
              for phase in dict.fromkeys(r['batch_stage'] for r in planned)
              if (subset := [r for r in planned if r['batch_stage'] == phase])}
    coverage_report = [dict(axes=names, total=mask.bit_count()*len(order),
                            before=sum((mask & before[g]).bit_count() for g in order),
                            after=sum((mask & coverage[g]).bit_count() for g in order))
                       for names,mask in zip(axis_names,masks)]
    with (OUT/'cases.jsonl').open('w') as f:
        for r in planned:
            f.write(json.dumps(r, sort_keys=True) + '\n')
    write(OUT/'summary.json', dict(status='prepared', compiler=str(compiler), compiler_sha256=summary['compiler_sha256'],
          manifest_sha256=sha(OUT/'cases.jsonl'), case_count=len(planned), wall_budget_seconds=WALL_LIMIT,
          estimated_serial_seconds=serial, planning_seconds=BUDGET, stages=phases, platforms=boards, targets=dict(used),
          four_way_coverage=coverage_report, apparent_nic_pairs_in_no_nic_designs_excluded=True,
          previous_nic_lbp_cases=36, planned_live_nic_pairs=len(boards)*len(levels['memory']),
          history_sources={str(p):sha(p) for p in sorted(input_history)}, known_logical_keys_checked=len(history),
          live_tree_receipts_checked=checked_receipts, pinned_input_count=pinned_input.cache_info().currsize,
          replayed_vcu118_failure_cases=0, duplicate_compile_recipes=0,
          time_basis='Per-target/platform nearest-rank p95 for observed wall time, multiplied by 1.18 plus 4 seconds per case. Target fallback where no platform sample exists. Parking 4 hours outside the planning budget.',
          scope='Single-worker pre-Vivado compiler run and generated-collateral audits. Coverage counts platform × family × option combinations. NIC mode counted only in rows with live SimpleNIC inputs.'))
    print(len(planned),serial,phases)
    print('four-way before/projected/total',*(sum(row[k] for row in coverage_report) for k in ('before','after','total')))
    print('priority',coverage_report[priority])


if __name__ == '__main__':
    main()

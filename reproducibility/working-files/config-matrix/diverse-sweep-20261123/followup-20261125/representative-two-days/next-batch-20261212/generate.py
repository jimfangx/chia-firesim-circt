#!/usr/bin/env python3
"""Plan fresh FireSim compiler cases from immutable inputs and observed history."""
from collections import Counter, defaultdict
from functools import cache
import fcntl
from itertools import combinations, product
from pathlib import Path
import hashlib
import heapq
import json
import math
import os
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[5]
LOCAL = ROOT / '.local/config-matrix'
MAIN = OUT.parent
LAST = MAIN / 'next-batch-20261209'
SWEEP = MAIN.parent.parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

AXES = tuple(a for a in matrix.AXES if a != 'nic_mode')
LEVELS = matrix.AXES
DEFAULTS = {a: values[0] for a, values in LEVELS.items()}
BOARDS = matrix.PLATFORMS
HOST_GIB = dict(corigin=8, f1=64, f2=64, nitefury=1, u200=16, u250=16,
                u280=16, v80=32, vcu118=4, vitis=16)
FAMILIES = {
    'Tacit': ('chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig'),
    'SPI/BOOM': ('chipyard.SmallSPIFlashRocketConfig', 'chipyard.SmallBoomV4Config'),
}
FAMILY = {target: family for family, targets in FAMILIES.items() for target in targets}
NIC_TARGETS = {'firechip.chip.FireSimCIRCTNICRocketConfig', 'firechip.chip.FireSimCIRCTTwoNICRocketConfig'}
BASELINES = 'current-source-baseline-20261120'
ARA = 'ara-original-resource-other9-platform-baselines-20261123'
NOC = 'constellation-target-baseline-20261122'
# Historical target-specific p95 values or conservative estimates for independent
# resource-heavy inputs. Measured successful timings take precedence below.
DESIGNS = (
    ('chipyard.QuadChannelRocketConfig', BASELINES, 75, {'vcu118'}),
    ('chipyard.MempressRocketConfig', BASELINES, 145, {'vcu118'}),
    ('chipyard.MultiTSI4RocketConfig', BASELINES, 95, set()),
    ('chipyard.MultiUART4RocketConfig', BASELINES, 70, set()),
    ('chipyard.GCDAXI4BlackBoxRocketConfig', BASELINES, 55, set()),
    ('chipyard.SmallNVDLARocketConfig', BASELINES, 75, set()),
    ('chipyard.IbexConfig', BASELINES, 30, set()),
    ('chipyard.Sodor5StageConfig', BASELINES, 25, set()),
    ('firechip.chip.FireSimCIRCTMulticlockRocketConfig', BASELINES, 115, set()),
    ('chipyard.V4096Ara2LaneRocketConfig', ARA, 90, set()),
    ('chipyard.V8192Ara4LaneShuttleConfig', ARA, 160, set()),
    ('chipyard.RadianceFP16ClusterConfig', 'radiance-FP16-current-F2-20261123', 850, set()),
    ('chipyard.VirgoConfig', 'virgo-current-source-20261123', 200, set()),
    ('constellation.test.TLTestConfigBiRingGD', NOC, 30, set()),
    ('constellation.test.TestConfig61', NOC, 55, set()),
    ('radiance.unittest.TensorUnitTestConfig', 'diverse-sweep-20261123/queue/inventory-9e20f3f7f863e081', 24, set()),
)
BUDGET = 44 * 3600
WALL_LIMIT = 48 * 3600


def read(path):
    return json.loads(path.read_text())


def lines(path):
    with path.open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def options(case):
    return tuple(case['settings'].get(axis, DEFAULTS[axis]) for axis in AXES)


def identity(case):
    t, p = case['target'], case['platform']
    nic = case['settings'].get('nic_mode', 'normal') if t in NIC_TARGETS else None
    return t, p, options(case), nic


def profile(board, settings):
    return '_'.join([settings[a] for a in AXES if settings[a]] + [BOARDS[board]])


def command(compiler, idx, meta, case):
    input_dir = Path(meta['cache_directory'])
    return [str(compiler), str(input_dir/'FireSim.fir'), '--annotation-file', str(input_dir/'FireSim.anno.json'),
            '--output-dir', str(OUT/'run'/f'case-{idx:05d}'/'candidate'), '--compile-baseline',
            '--platform-config', profile(case['platform'], case['settings']), '--output-filename-base',
            'FireSim-generated', '--nic-mode='+case['settings']['nic_mode']]


def timing_model(memory):
    if not memory:
        return 'default'
    if memory.startswith('LBP'):
        return 'latency_pipe'
    return 'fcfs' if memory.startswith('FCFS') else 'frfcfs'


def capacity(annotations):
    regions = defaultdict(list)
    entries = []
    for anno in annotations:
        if anno.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel':
            key = anno['widgetConstructorKey']
            regions[key['memoryRegionName']].extend(key['axi4Edge']['address'])
            entries.append(key['memoryRegionName'])
    size = sum((max(a['base'] | a['mask'] for a in pool) - min(a['base'] for a in pool) + 4096)
               // 4096 * 4096 for pool in regions.values())
    return size, sorted(entries)


@cache
def frontend_digest(path):
    return matrix.digest(path) if path.is_file() else None


@cache
def pin(source, key, expected_receipt=None):
    receipt_path = source/'result.json'
    receipt = read(receipt_path)
    assert receipt['status'] == 'elaborated' and receipt['input_schema'] == matrix.INPUT_SCHEMA
    digest = matrix.digest(receipt_path)
    assert expected_receipt is None or digest == expected_receipt
    dest = OUT/'run/inputs'/key
    dest.mkdir(parents=True, exist_ok=True)
    recorded = receipt['products']
    assert {'FireSim.fir', 'FireSim.anno.json', 'FireSim.frontend.anno.json'} <= recorded.keys()
    for name, expected in {'result.json': digest, **recorded}.items():
        src, target = source/name, dest/name
        assert src.is_file() and not src.is_symlink() and matrix.digest(src) == expected, src
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            os.link(src, target)
        assert target.samefile(src) or matrix.digest(target) == expected
    argv = receipt.get('command', [])
    frontend = Path(argv[argv.index('-cp')+1]) if '-cp' in argv else None
    return dict(cache_directory=str(dest), cache_source=str(source), input_key=key,
                input_receipt_sha256=digest, input_sha256=recorded,
                compose=receipt['configs'], frontend=str(frontend) if frontend else None,
                frontend_sha256=frontend_digest(frontend) if frontend else receipt.get('frontend_sha256'))


def main():
    prev_summary = read(LAST/'summary.json')
    assert matrix.digest(LAST/'cases.jsonl') == prev_summary['manifest_sha256']
    compiler = Path(prev_summary['compiler'])
    compiler_hash = prev_summary['compiler_sha256']
    assert matrix.digest(compiler) == compiler_hash
    existing = set()
    passed = defaultdict(set)
    elapsed = defaultdict(list)
    seen_timing = set()
    history = {LAST/'summary.json'}
    targets = set(FAMILY) | {t for t, _, _, _ in DESIGNS}

    def observe(case, success=False, seconds=None):
        if case.get('target') not in targets or case.get('platform') not in BOARDS or 'settings' not in case:
            return False
        target, board, opts, nic = key = identity(case)
        existing.add(key)
        if success and all(v in LEVELS[a] for a, v in zip(AXES, opts)):
            passed[target, board].add(opts)
            if seconds and (key, seconds) not in seen_timing:
                elapsed[target, board].append(seconds)
                seen_timing.add((key, seconds))
        return True

    templates = {}
    for folder in (MAIN, *(MAIN/f'next-batch-202612{d}' for d in ('03','06','09'))):
        ledger, manifest = folder/'run/ledger.jsonl', folder/'cases.jsonl'
        history.update((ledger, manifest))
        rows = list(lines(manifest))
        endings = {e['index']:e for e in lines(ledger) if e['event']=='terminal'}
        assert set(endings) == set(range(len(rows))), folder
        for i, row in enumerate(rows):
            e = endings[i]
            case = row['case']
            if e.get('case'):
                assert e['case'] == case
            ok = e['status'] in ('compiled', 'audited')
            observe(case, ok, e.get('elapsed_seconds'))
            if folder == LAST and ok and case['target'] in FAMILY:
                templates.setdefault((case['target'], case['platform'], bool(case['settings']['counter'])), row)

    retry_path = LAST/'timeout-recovery/case-03641/result.json'
    retry = read(retry_path)
    assert retry['case'] == rows[3641]['case'] and retry['status'] == 'audited'
    assert retry['compiler_sha256'] == compiler_hash and retry['manifest_sha256'] == prev_summary['manifest_sha256']
    observe(retry['case'], True, retry['elapsed_seconds'])
    history.add(retry_path)
    recovery_path = MAIN/'next-batch-20261206/vcu118-recovery/case-resolutions.json'
    history.add(recovery_path)
    for e in read(recovery_path)['cases']:
        receipt = Path(e['audited_replay'])
        assert matrix.digest(receipt) == e['audited_replay_sha256'] and read(receipt)['status'] == 'audited'
        history.add(receipt)
        observe(e['case'], True, e['seconds'])

    archive = LOCAL/'ledger-only-20261123'
    for name in ('historical-native-purge.jsonl','retired-products-purge.jsonl','audited-purge.jsonl'):
        path = archive/name
        history.add(path)
        for e in lines(path):
            observe(e)
    for name in ('results.jsonl','effective-option-audit.jsonl'):
        path = SWEEP/'queue'/name
        history.add(path)
        for e in lines(path):
            if name == 'effective-option-audit.jsonl':
                observe(e, e['status'] == 'passed')
            elif e['event'] == 'terminal':
                observe(e['case'])
    followups = MAIN.parent/'verified-followup-cases.json'
    history.add(followups)
    for e in read(followups):
        if e['case']['target'] in FAMILY and not e.get('native_flag'):
            source = Path(e['followup_receipt'])
            proof = read(source)
            assert proof['case_id'] == e['case_id'] and proof['returncode'] == 0 and proof['products']
            assert not proof.get('activation_error')
            history.add(source)
            observe(e['case'], True)

    checked_receipts = Counter()
    receipt_proof = hashlib.sha256()
    stable_vitis = set()
    for directory, dirs, files in os.walk(LOCAL):
        dirs[:] = sorted(d for d in dirs if d not in {
            '.git','__pycache__','candidate','inputs','native','classes','target',
        } and not d.startswith('next-batch-20261212'))
        path = Path(directory)
        if path.parent.name != 'rows' or 'result.json' not in files:
            continue
        receipt = path/'result.json'
        e = read(receipt)
        ok = e.get('status') == 'compiled'
        # Native receipts block duplicate recipes. They supply timing, but do
        # not contribute to family projections without confirmed option audits.
        if observe(e, False):
            receipt_proof.update(f'{receipt.relative_to(LOCAL)} {matrix.digest(receipt)}\n'.encode())
            checked_receipts[e['target']] += 1
            if ok:
                if e.get('elapsed_seconds') or e.get('seconds'):
                    elapsed[e['target'], e['platform']].append(e.get('elapsed_seconds') or e['seconds'])
                if e['platform'] == 'vitis':
                    stable_vitis.add(e['target'])
    for name in ('vitis-multi-fased-crossbar/target-replays.json',
                 'radiance-all10-qualified-audit-20261123/verification.json',
                 'ara-verified-native-archive-20261123/verification.json'):
        history.add(LOCAL/name)
    # These independently qualified runs cover the updated FASED crossbar,
    # recovered accelerator inputs and the corresponding Vitis shell.
    stable_vitis.update({'chipyard.QuadChannelRocketConfig', 'chipyard.MempressRocketConfig',
                         'chipyard.RadianceFP16ClusterConfig','chipyard.V8192Ara4LaneShuttleConfig'})

    exclusions_path = MAIN/'already-tested-exclusions.json'
    history.add(exclusions_path)
    exclusions = read(exclusions_path)
    denied = set(exclusions['exclude_observed_interface_group_members']) | set(
        exclusions['source_compositions_checked_separately']['bare_base_config_names'])
    assert targets.isdisjoint(denied)
    assert set(exclusions['exclude_short_names']).isdisjoint(t.split('.')[-1] for t in targets)

    def input_for(target, folder):
        sources = []
        for receipt in (LOCAL/folder).glob('inputs/*/result.json'):
            data = read(receipt)
            if data.get('target') == target and data['status'] == 'elaborated':
                anno = read(receipt.parent/'FireSim.anno.json')
                explicit = {a['label'] for a in anno if a['class'].endswith('.AutoCounterFirrtlAnnotation')
                            and not a.get('coverGenerated')}
                sources.append((len(explicit), receipt.parent, anno, sorted(explicit)))
        assert sources, (target, folder)
        _, source, anno, labels = max(sources)
        size, regions = capacity(anno)
        widgets = Counter(a.get('widgetClass','').split('.')[-1] for a in anno)
        return pin(source,source.name), size, regions, labels, widgets, anno

    from audit_history import ILA_CLASSES, historical, key as audit_key

    design_inputs = {target:input_for(target,folder) for target,folder,_,_ in DESIGNS}
    family_inputs = defaultdict(set)
    for (target,_,_), row in templates.items():
        folder = Path(row['prerequisite_evidence']['cache_directory'])
        family_inputs[target].add(folder/'FireSim.anno.json')
    no_ila_probes = {t for t, files in family_inputs.items() if all(
        not any(a['class'] in ILA_CLASSES for a in read(path)) for path in files)}
    no_ila_probes.update(t for t, entry in design_inputs.items()
                         if not any(a['class'] in ILA_CLASSES for a in entry[-1]))
    assert set(FAMILY) <= no_ila_probes, 'Family ILA coverage requires probe-aware lanes'

    print('Indexing recipes from previous manifests, ledgers and receipts.', flush=True)
    _, prior_effective, _, audit_sources = historical(targets, no_ila_probes)
    assert not audit_sources['parse_errors'], audit_sources['parse_errors'][:5]
    used_effective = set(prior_effective)
    for t,b,r,_ in existing:
        used_effective.add(audit_key(t,b,dict(zip(AXES,r)),no_ila_probes,True))

    def effective_key(t,b,recipe):
        return audit_key(t,b,dict(zip(AXES,recipe)),no_ila_probes,True)

    def fresh(t,b,recipe):
        return effective_key(t,b,recipe) not in used_effective

    # Use an explicit, legal representative for each equivalent profile.
    def canonical(recipe, collapse_ila):
        settings = dict(zip(AXES,recipe))
        if settings['counter'] == 'WithAutoCounterPrintf':
            settings['prints'] = 'WithPrintfSynthesis'
        if collapse_ila and settings['ila']:
            settings['ila'] = 'WithAutoILA_ILADepth1024'
        return tuple(settings[a] for a in AXES)

    for (t,b), recipes in passed.items():
        passed[t,b] = {canonical(r, t in no_ila_probes) for r in recipes}
    initial_keys = existing.copy()
    selected = []
    serial = 0
    estimated = {t: s for t, _, s, _ in DESIGNS}

    @cache
    def duration(target, board):
        samples = sorted(elapsed[target, board])
        if target in FAMILY:
            fallback = sorted(s for (t,p), ss in elapsed.items() if t == target for s in ss)
            use = samples if len(samples) >= 5 else fallback
            assert use
            return math.ceil(use[math.ceil(.95*len(use))-1]*1.18+4)
        if len(samples) >= 5:
            return math.ceil(samples[math.ceil(.95*len(samples))-1]*1.25+5)
        return estimated[target]

    def add(target, board, recipe, stage, meta, audit, physical, variant='original', gain=0):
        nonlocal serial
        settings = {**DEFAULTS, **dict(zip(AXES, recipe))}
        case = dict(target=target, platform=board, settings=settings, variant=variant)
        ident = identity(case)
        assert ident not in existing and fresh(target,board,recipe), ident
        assert physical <= HOST_GIB[board] << 30
        seconds = duration(target, board)
        if serial + seconds > BUDGET:
            return False
        idx = len(selected)
        selected.append(dict(next_batch_index=idx, batch_stage=stage, case=case,
                             argv=command(compiler, idx, meta, case), execution='native_pinned_input',
                             effective_profile=profile(board, settings), compiler_sha256=compiler_hash,
                             prerequisite_evidence=meta, estimate_seconds=seconds, audit=audit,
                             physical_memory_check={'allocated_bytes':physical,'max_physical_bytes':HOST_GIB[board]<<30},
                             uncovered_projections=gain))
        existing.add(ident)
        used_effective.add(effective_key(target,board,recipe))
        serial += seconds
        return True

    @cache
    def pinned_template(t, b, counter):
        row = templates[t,b,counter]
        meta = row['prerequisite_evidence']
        pinned = pin(Path(meta['cache_directory']),meta['input_key'],meta['input_receipt_sha256'])
        if meta.get('frontend_sha256'):
            assert not pinned['frontend_sha256'] or meta['frontend_sha256'] == pinned['frontend_sha256']
            pinned = {**pinned, 'frontend_sha256': meta['frontend_sha256']}
        return row, pinned

    def add_family(t, b, recipe, stage, gain):
        row, meta = pinned_template(t,b,bool(recipe[AXES.index('counter')]))
        return add(t,b,recipe,stage,meta,row['audit'],row['physical_memory_check']['allocated_bytes'],
                   row['case']['variant'],gain)

    print(f'{len(initial_keys)} historical recipes checked. Planning four-way coverage.', flush=True)
    groups4 = tuple(combinations(range(len(AXES)),4))
    all_options = sorted({canonical(r,True) for r in product(*(LEVELS[a] for a in AXES))})

    def projection(groups, recipe):
        return {(group, tuple(recipe[i] for i in group)) for group in groups}

    projected = {r:projection(groups4,r) for r in all_options}
    universe4 = set().union(*projected.values())
    open4 = {}
    for b in prev_summary['platforms']:
        for family, members in FAMILIES.items():
            covered = set().union(*(projected[r] for t in members for r in passed[t,b]))
            open4[b,family] = universe4 - covered
    before4 = sum(map(len,open4.values()))
    for (b,family), missing in open4.items():
        def target_for(recipe):
            candidates = [t for t in FAMILIES[family]
                          if fresh(t,b,recipe) and
                          (t,b,bool(recipe[AXES.index('counter')])) in templates]
            return min(candidates,key=lambda t:(duration(t,b),t),default=None)
        heap = [(-len(p & missing),r) for r,p in projected.items() if p & missing and target_for(r)]
        heapq.heapify(heap)
        while heap and missing:
            score, recipe = heapq.heappop(heap)
            gain = projected[recipe] & missing
            t = target_for(recipe)
            if not gain or t is None:
                continue
            if -score != len(gain):
                heapq.heappush(heap,(-len(gain),recipe))
                continue
            assert add_family(t,b,recipe,'remaining_four_way',len(gain))
            missing.difference_update(gain)
    after4 = sum(map(len,open4.values()))
    print(f'Four-way gaps {before4} -> {after4}, {len(selected)} cases, {serial}s.', flush=True)

    # Pick profiles per target and board, taking the biggest remaining pair
    # or triple coverage gain. Limit long accelerator lanes while still giving
    # each compatible board an independent option probe.
    lanes = []
    skipped = {}
    for t,folder,_,exclude_boards in DESIGNS:
        meta, physical, regions, labels, widgets, anno = design_inputs[t]
        assert not widgets['SimpleNICBridgeModule']
        active = {
            'memory': LEVELS['memory'] if regions else [''],
            'counter': LEVELS['counter'] if labels else [''],
            'asserts': LEVELS['asserts'],
            'prints': LEVELS['prints'],
            'ram': LEVELS['ram'],
            'threading': LEVELS['threading'] if any(
                a['class'].endswith('.FirrtlEnableModelMultiThreadingAnnotation') for a in anno) else [''],
            'ila': LEVELS['ila'] if any('FirrtlFpgaDebugAnnotation' in a['class'] for a in anno) else [''],
        }
        recipes = sorted({canonical(r,t in no_ila_probes) for r in product(*(active[a] for a in AXES))})
        active_idx = [i for i,a in enumerate(AXES) if len(active[a]) > 1]
        pairs = tuple(combinations(active_idx,2))
        triples = tuple(combinations(active_idx,3))
        local_projections = {r:(projection(pairs,r),projection(triples,r)) for r in recipes}
        for b in BOARDS:
            reason = ('pinned input exceeds host memory' if physical > HOST_GIB[b] << 30 else
                      'host AXI ID width requires a separate reviewed lane' if b in exclude_boards else
                      'no qualified Vitis input or bridge shell pairing' if b == 'vitis' and t not in stable_vitis else '')
            if reason:
                skipped[f'{t}/{b}'] = reason
                continue
            qualified = passed[t,b].intersection(local_projections)
            covered2 = set().union(*(local_projections[r][0] for r in qualified))
            covered3 = set().union(*(local_projections[r][1] for r in qualified))
            cost = duration(t,b)
            lane_limit = min(28, max(2, 2600//cost))
            audit = dict(fased_models=len(regions), fased_regions=regions, counter_labels=labels,
                         ctc_widgets=0, nic_widgets=0, blockdev_widgets=widgets['BlockDevBridgeModule'],
                         debugrob_endpoints=[], host_id_reuse=None)
            eligible = {r for r in recipes if fresh(t,b,r) and any(r)}
            lanes.append((t,b,meta,physical,audit,local_projections,covered2,covered3,eligible,lane_limit))

    seen_models = defaultdict(set)
    model_rotation = ('fcfs','frfcfs','latency_pipe','default')
    for round_no in range(max(lane[-1] for lane in lanes)):
        for lane_index, lane in enumerate(lanes):
            t,b,meta,physical,audit,projections,covered2,covered3,eligible,limit = lane
            if not eligible or round_no >= limit:
                continue
            models = seen_models[t,b]
            preferred = model_rotation[(lane_index + round_no) % len(model_rotation)]
            def rank(recipe):
                p2,p3 = projections[recipe]
                model = timing_model(recipe[AXES.index('memory')])
                return (model not in models, model == preferred and model not in models,
                        len(p2-covered2), len(p3-covered3), sum(bool(v) for v in recipe), recipe)
            recipe = max(eligible,key=rank)
            new_model, _, n2, n3, _, _ = rank(recipe)
            if round_no >= 2 and not (new_model or n2 or n3):
                continue
            if not add(t,b,recipe,'design_option_expansion',meta,
                       {**audit,'counter_labels':audit['counter_labels'] if recipe[AXES.index('counter')] else []},
                       physical,gain=n2+n3):
                continue
            eligible.remove(recipe)
            models.add(timing_model(recipe[AXES.index('memory')]))
            p2,p3 = projections[recipe]
            covered2.update(p2)
            covered3.update(p3)
    print(f'Design expansion complete: {len(selected)} cases, {serial}s so far.', flush=True)

    # Spend remaining time on five-option interactions beyond the previous
    # four-way objective on the same platform and family groups.
    groups5 = tuple(combinations(range(len(AXES)),5))
    project5 = {r:projection(groups5,r) for r in all_options}
    options_by_lane = {}
    five_groups = [(b,f) for b in prev_summary['platforms'] for f in FAMILIES]
    covered5 = {}
    planned_by_group = defaultdict(list)
    for row in selected:
        t,b,recipe,_ = identity(row['case'])
        if t in FAMILY:
            planned_by_group[b,FAMILY[t]].append(recipe)
    for b,f in five_groups:
        covered5[b,f] = set().union(*(project5[r] for t in FAMILIES[f] for r in passed[t,b]),
                                    *(project5[r] for r in planned_by_group[b,f]))
        heap = []
        for r in all_options:
            if any((t,b,bool(r[1])) in templates and fresh(t,b,r) for t in FAMILIES[f]):
                missing = project5[r] - covered5[b,f]
                if missing:
                    heap.append((-len(missing),r))
        heapq.heapify(heap)
        options_by_lane[b,f] = heap
    before5 = sum(map(len,covered5.values()))
    while serial < BUDGET:
        filled = False
        for b,f in five_groups:
            heap = options_by_lane[b,f]
            while heap:
                score,r = heapq.heappop(heap)
                gain = project5[r] - covered5[b,f]
                choices = [t for t in FAMILIES[f] if (t,b,bool(r[1])) in templates
                           and fresh(t,b,r) and serial + duration(t,b) <= BUDGET]
                if not choices or not gain:
                    continue
                if -score != len(gain):
                    heapq.heappush(heap,(-len(gain),r))
                    continue
                t = min(choices,key=lambda t:(duration(t,b),t))
                assert add_family(t,b,r,'new_five_way',len(gain))
                covered5[b,f].update(gain)
                filled = True
                break
        if not filled:
            break

    assert len(selected) == len(existing-initial_keys)
    first = set()
    priority, rest = [], []
    for row in selected:
        pair = (row['case']['target'], row['case']['platform'])
        if row['batch_stage'] == 'design_option_expansion' and pair not in first:
            priority.append(row)
            first.add(pair)
        else:
            rest.append(row)
    selected = priority + rest
    for index, row in enumerate(selected):
        row['next_batch_index'] = index
        row['argv'] = command(compiler, index, row['prerequisite_evidence'], row['case'])
    stages = defaultdict(Counter)
    for row in selected:
        stages[row['batch_stage']].update(cases=1, estimated_seconds=row['estimate_seconds'])
    manifest = OUT/'cases.jsonl'
    temp = manifest.with_suffix('.tmp')
    with temp.open('w') as stream:
        for row in selected:
            stream.write(json.dumps(row, sort_keys=True) + '\n')
    temp.replace(manifest)
    write(OUT/'summary.json', dict(status='prepared', case_count=len(selected), compiler=str(compiler),
          compiler_sha256=compiler_hash, manifest_sha256=matrix.digest(manifest),
          estimated_serial_seconds=serial, planning_seconds=BUDGET, wall_budget_seconds=WALL_LIMIT,
          stages=stages, platforms=sorted({r['case']['platform'] for r in selected}),
          targets=Counter(r['case']['target'] for r in selected),
          rows_by_platform=Counter(r['case']['platform'] for r in selected),
          design_expansion_memory_models=Counter(
              timing_model(r['case']['settings']['memory']) for r in selected
              if r['batch_stage'] == 'design_option_expansion' and r['audit']['fased_models']),
          prior_logical_recipes_checked=len(initial_keys), prior_effective_recipes_checked=len(prior_effective),
          effective_duplicate_rules=['normalize profile aliases and NIC mode on non-NIC inputs',
               'AutoCounterPrintf enables print synthesis',
               'ILA depth is irrelevant when the target inputs have no probes'],
          retained_native_receipts_checked=checked_receipts,
          retained_native_receipts_digest=receipt_proof.hexdigest(), duplicate_prior_recipes=0,
          first_design_platform_probes=len(priority),
          four_way_missing_before=before4, four_way_missing_after_projected=after4,
          new_five_way_projections=sum(map(len,covered5.values()))-before5, skipped_target_platform_pairs=skipped,
          history_sources={str(p.relative_to(ROOT)):matrix.digest(p) for p in sorted(history)},
          scope='Pre-Vivado compiler and generated collateral; an option projection is planned, not a pass.'))
    print(f'{len(selected)} new cases, {serial}s estimated. {dict(stages)}', flush=True)


if __name__ == '__main__':
    run = OUT/'run'
    run.mkdir(exist_ok=True)
    with (run/'runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (run/'ledger.jsonl').exists():
            raise SystemExit('Refusing to replace a manifest with a run ledger')
        main()

"""Generate a timed follow-up plan and full coverage and failure ledgers."""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

out = Path(__file__).resolve().parent
queue = out.parent / 'queue'
plans = out.parents[1] / 'ledger-only-20261123'


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def save(name, value):
    (out / name).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def write_csv(name, header, rows):
    with (out / name).open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def percentile(values, p):
    return sorted(values)[max(0, math.ceil(p * len(values)) - 1)]


journal = lines(queue / 'results.jsonl')
pending = lines(plans / 'diverse-option-plan/pending.jsonl')
indices = {hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest(): i
           for i, c in enumerate(pending)}
starts = {r['case_id']: r for r in journal if r['event'] == 'started'}
cases = {indices[r['case_id']]: r for r in journal if r['event'] == 'terminal'}
assert len(cases) == len(pending)

timings = {}
sample = defaultdict(list)
pairs = defaultdict(Counter)
write_rows = []
for i, row in sorted(cases.items()):
    c = row['case']
    start = starts.get(row['case_id'], {}).get('time')
    stop = row.get('time')
    elapsed = round(stop - start, 3) if start is not None and stop is not None else None
    pair = c['platform'], c['target']
    pairs[pair][row['status']] += 1
    if elapsed is not None:
        timings[i] = elapsed
        for key in ('all', row['status'], c['phase'], pair, c['target']):
            sample[key].append(elapsed)
        if row['status'] == 'compiled':
            sample[('successful', c['target'])].append(elapsed)
    write_rows.append((i, *pair, c['phase'], row['status'], elapsed,
                       json.dumps(c['settings'], sort_keys=True), c['inventory'], row['case_id']))
write_csv('tested-cases.csv',
          ['case_index', 'platform', 'target', 'phase', 'status', 'seconds',
           'settings', 'inventory', 'case_id'], write_rows)
write_csv('tested-pairs.csv', ['platform', 'target', 'compiled', 'failed'],
          [(p, t, n['compiled'], n['failed']) for (p, t), n in sorted(pairs.items())])
write_csv('tested-platforms.csv', ['platform', 'target_count', 'cases', 'compiled', 'failed'],
          [(p, len(rows), sum(sum(n.values()) for n in rows), sum(n['compiled'] for n in rows),
            sum(n['failed'] for n in rows))
           for p in sorted({p for p, _ in pairs})
           for rows in [[n for (platform, _), n in pairs.items() if platform == p]]])

failure_handoff = read(queue / 'failure-handoff.json')
receipts = defaultdict(list)
for path in queue.glob('inventory-*/rows/*/result.json'):
    row = read(path)
    receipts[path.parent.parent.parent, row.get('target'), row.get('platform')].append((path, row))
failures = defaultdict(list)
triage = []
for f in failure_handoff['failures']:
    i, case = f['index'], f['case']
    r = f['failure_receipt']
    status = r['status']
    command = f['runner_command']
    output = Path(command[command.index('--output') + 1])
    path, native = next(((p, n) for p, n in receipts[output, case['target'], case['platform']]
                         if n.get('settings') == case['settings'] and n.get('status') == status),
                        (None, {}))
    diagnostic = r.get('native_stderr_tail') or native.get('stderr_tail') or ''
    if isinstance(diagnostic, list):
        diagnostic = '\n'.join(diagnostic)
    if status == 'elaboration_failed':
        input_dir = r.get('input_dir') or native.get('input_dir')
        stderr = (Path(input_dir) / 'stderr.log').read_text() if input_dir and (Path(input_dir) / 'stderr.log').exists() else ''
        reason = 'frontend_missing_hls' if 'vitis_hls: No such file' in stderr else 'frontend_chisel_elaboration'
        diagnostic = next((line for line in stderr.splitlines()
                           if 'vitis_hls: No such file' in line or 'Caused by:' in line),
                          r.get('frontend_stderr_tail') or '')
    elif status == 'runner_integrity_failed':
        reason = 'runner_dropped_host_id_reuse'
        diagnostic = Path(f['runner_log']).read_text().splitlines()[-1]
    else:
        signatures = {
            'EnumComponentAnnotation': 'compiler_enum_component_dedup',
            'no proved legacy internal reference': 'compiler_radiance_memory_annotation',
            'unrecognized diagnostic output: FireSim_ep_3_reset_source': 'compiler_missing_CTC_bridge',
            'multiple BlockDev constructors': 'compiler_missing_multi_BlockDev',
            'external DebugROBPopTrace': 'source_DebugROB_DPI_requires_host_adapter',
            'exceeds physical host memory capacity': 'platform_memory_capacity',
            'host ID reuse is required': 'configuration_requires_host_id_reuse',
            'Vitis source platform incompatibility': 'source_vitis_stream_limitation',
        }
        reason = next((cause for marker, cause in signatures.items() if marker in diagnostic), 'unclassified')
    failures[reason].append(i)
    triage.append(dict(index=i, case_id=f['case_id'], platform=case['platform'], target=case['target'],
                       disposition=reason, diagnostic=diagnostic.strip(),
                       receipt=str(path) if path else r.get('receipt') or r.get('native_receipt'),
                       runner_log=f['runner_log']))
save('failure-triage.json', sorted(triage, key=lambda r: r['index']))

next_cases = []
selected = set()


def select(i, phase, expectation='compile_and_check_activation', native_flag=None):
    row = cases[i]
    key = i, native_flag
    if key in selected:
        return
    c = row['case']
    measured = sample.get(('successful', c['target'])) or sample[c['phase']] or sample['compiled']
    # Use the slower of the original duration and p95 successful time for its
    # design, since an early failure rarely estimates a complete compile.
    seconds = math.ceil(1.25 * max(timings.get(i, 0), percentile(measured, .95)))
    next_cases.append(dict(phase=phase, original_index=i, case_id=row['case_id'], case=c,
                           estimate_seconds=seconds, expected=expectation, native_flag=native_flag))
    selected.add(key)


for p in sorted({p for p, _ in pairs}):
    candidates = [i for i in failures['compiler_enum_component_dedup']
                  if cases[i]['case']['platform'] == p]
    for mode in ['WithAutoCounter', 'WithAutoCounterPrintf']:
        matching = [i for i in candidates if cases[i]['case']['settings'].get('counter') == mode]
        if matching:
            select(max(matching, key=lambda i: sum(bool(v) for v in cases[i]['case']['settings'].values())),
                   'threaded_dedup_gate')
    controls = [i for i, row in cases.items() if row['case']['platform'] == p and row['status'] == 'compiled'
                and row['case']['target'] in ('chipyard.TacitRocketConfig', 'chipyard.SmallSPIFlashRocketConfig')
                and row['case']['settings'].get('threading') and row['case']['settings'].get('counter')]
    if controls:
        select(min(controls, key=lambda i: timings.get(i, float('inf'))), 'independent_design_control')

for i in failures['compiler_enum_component_dedup']:
    if (i, None) not in selected:
        select(i, 'remaining_threaded_rows_after_gate')
for kind in ('compiler_radiance_memory_annotation', 'compiler_missing_CTC_bridge',
             'compiler_missing_multi_BlockDev'):
    for i in failures[kind]:
        select(i, 'after_corresponding_compiler_support', expectation='compile_after_support_is_implemented')
for i, flag in [(240, '--host-memory-id-reuse=0,2'), (241, '--host-memory-id-reuse=4,8'),
                (244, '--host-memory-id-reuse=0,2'), (245, '--host-memory-id-reuse=4,8'),
                (158, '--host-memory-id-reuse=4,8'), (279, '--control-address-bits=16')]:
    select(i, 'explicit_native_parameters', native_flag=flag)
for issue in read(queue / 'option-audit-handoff.json')['issues']:
    if issue['id'] == 'pre_vivado_activation_audit_incomplete':
        quad_audit = out / 'quad-channel-audit.json'
        audited = {r['index'] for r in read(quad_audit)
                   if r['result']['status'] == 'passed_live_FASED_architecture_and_driver_map'} if quad_audit.exists() else set()
        for row in issue['affected_cases']:
            if row['index'] != 279 and row['index'] not in audited:
                select(row['index'], 'activation_after_evidence_or_fix',
                       expectation='inspect emitted FASED modules or selected original counter events')

representative = plans / 'representative-plan'
credits = lines(plans / 'diverse-option-plan/credited.jsonl')
successful_pairs = {k for k, n in pairs.items() if n['compiled']}
credit_pairs = {(c['platform'], c['target']) for c in credits}
coverage = read(representative / 'contract-platform-coverage.json')
designs = {g['signature']: g for g in read(representative / 'design-groups.json')}
contract_state = {(x['signature'], x['platform']): x['state'] for x in coverage}
new_pairs = []
canon = next(c for c in pending if c['phase'] == 'historical_baseline')
manifest = read(Path(canon['inventory']))
eligible = {t.get('target') or t.get('class') or t.get('name') for t in manifest['targets']
            if t.get('eligibility') != 'excluded'}
# Use designs with a fresh successful baseline somewhere. Expand represented
# compiler-facing groups across platforms before repeating equivalent designs.
picks_per_platform = Counter()
for g in sorted(designs.values(), key=lambda g: g['representative']):
    target = g['representative']
    if target not in eligible or not any(t == target for _, t in successful_pairs):
        continue
    options = [p for p, _ in sorted({(p, '') for p, _ in pairs})
               if contract_state[g['signature'], p] == 'outside_fresh_platform_panel'
               and (p, target) not in pairs and (p, target) not in credit_pairs
               and picks_per_platform[p] < 4]
    if not options:
        continue
    platform = min(options, key=lambda p: (picks_per_platform[p], p))
    secs = math.ceil(1.5 * percentile(sample.get(('successful', target), sample['reference_baseline']), .95))
    new_pairs.append(dict(phase='new_contract_platform_baseline', signature=g['signature'],
                          case=dict(canon, target=target, platform=platform),
                          expected='attempt_pre_vivado_compile', estimate_seconds=secs))
    picks_per_platform[platform] += 1

deferred = [x for x in triage if x['disposition'] in (
    'platform_memory_capacity', 'source_vitis_stream_limitation', 'frontend_missing_hls',
    'frontend_chisel_elaboration', 'source_DebugROB_DPI_requires_host_adapter')]
save('deferred-cases.json', deferred)
next_cases.extend(new_pairs)
for row in next_cases:
    if row['phase'] == 'activation_after_evidence_or_fix':
        row['input_requirement'] = 'Select reachable original TLFIFOFixer cover events before recompiling Cospike.'
    elif row.get('original_index') == 279:
        row['input_requirement'] = 'Select reachable original cover events and verify the explicit control width in generated RTL.'
    elif row['phase'] == 'after_corresponding_compiler_support':
        row['input_requirement'] = 'Requires the relevant compiler fix or support for every original bridge instance.'
phase_stats = defaultdict(Counter)
verified_cases = []
outstanding = []
bridge_audit = out / 'bridge-verification' / 'bridge-output-audit.json'
bridge_verified = {r['index'] for r in read(bridge_audit)} if bridge_audit.exists() else set()
for c in next_cases:
    index = c.get('original_index')
    compile_verification = out / 'verification' / f'case-{index}' / 'result.json'
    selected_counter = out / 'cospike-selected-counter' / str(index) / 'result.json'
    checked = bridge_audit if index in bridge_verified else None
    if selected_counter.is_file():
        record = read(selected_counter)
        if record['returncode'] == 0 and not record['missing_labels']:
            checked = selected_counter
    if compile_verification.is_file() and index != 279:
        record = read(compile_verification)
        if record['returncode'] == 0 and not record.get('activation_error'):
            checked = compile_verification
    if checked:
        verified_cases.append(dict(c, followup_receipt=str(checked)))
    else:
        outstanding.append(c)
save('verified-followup-cases.json', verified_cases)
(out / 'all-followup-cases.jsonl').write_text(''.join(json.dumps(c, sort_keys=True) + '\n' for c in next_cases))
for c in outstanding:
    phase_stats[c['phase']]['cases'] += 1
    phase_stats[c['phase']]['serial_seconds'] += c['estimate_seconds']
(out / 'next-cases.jsonl').write_text(''.join(json.dumps(c, sort_keys=True) + '\n' for c in outstanding))
save('plan-summary.json', dict(
    measured_count=len(timings), measured_seconds=round(sum(timings.values()), 1),
    elapsed_median_seconds=round(median(timings.values()), 1),
    elapsed_p95_seconds=percentile(list(timings.values()), .95),
    elapsed_max_seconds=max(timings.values()),
    failure_counts={k: len(v) for k, v in failures.items()},
    phase_estimates=phase_stats, total_proposed=len(next_cases), already_verified=len(verified_cases),
    outstanding_cases=len(outstanding), deferred_count=len(deferred),
    qualification_boundary='CIRCT compile and applicable artifact audits, before Vivado',
    estimate_method='Measured per-design p95 of passing rows when available, else phase p95. Keep at least original elapsed time and add 25% for replays and 50% for new combinations. Estimates are serial and planning estimates for unsupported cases are especially uncertain.',
    gating='Run threaded dedup gate and independent controls before remaining threaded rows. Run compiler feature and activation cases after matching fixes. Verify no required native flag was omitted.'))

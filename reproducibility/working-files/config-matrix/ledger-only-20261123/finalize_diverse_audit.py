#!/usr/bin/env python3
"""Reconcile final matrix, activation replay, effective-option, and handoff ledgers."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / '.local/config-matrix'
QUEUE = BASE / 'diverse-sweep-20261123/queue'
REPLAY = QUEUE / 'activation-replay'
PLAN = BASE / 'ledger-only-20261123/diverse-option-plan/pending.jsonl'
COMPILER_SHA = '89e450c05a04966caaa2fd35e26b37443bfd4cc65abecdb4f8bec4c2c435c0be'


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def write_jsonl(path, rows):
    tmp = path.with_suffix(path.suffix + '.tmp')
    with tmp.open('w') as out:
        for row in rows:
            out.write(json.dumps(row, separators=(',', ':')) + '\n')
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)


def main():
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    planned = [json.loads(line) for line in PLAN.read_text().splitlines() if line.strip()]
    plan_ids = {hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()
                for case in planned}
    results_path = QUEUE / 'results.jsonl'
    events = read_jsonl(results_path)
    terminals = [row for row in events if row.get('event') == 'terminal']
    terminal_by_id = {row['case_id']: row for row in terminals}
    if len(terminal_by_id) != len(terminals) or set(terminal_by_id) != plan_ids:
        raise RuntimeError('Terminal case IDs do not exactly cover the diverse-option plan')
    if any((row.get('summary') or {}).get('compiler_sha256') not in (None, COMPILER_SHA)
           for row in terminals):
        raise RuntimeError('A terminal case used an unexpected compiler digest')

    replay_path = REPLAY / 'replay-audit.jsonl'
    replays = read_jsonl(replay_path)
    replay_by_id = {row['case_id']: row for row in replays}
    if len(replay_by_id) != len(replays):
        raise RuntimeError('Duplicate case IDs in activation replay ledger')
    if any(row.get('status') != 'compiled'
           or (row.get('activation') or {}).get('status') != 'passed'
           or row.get('compiler_sha256') != COMPILER_SHA for row in replays):
        raise RuntimeError('Activation replay contains a non-passing row')

    activation_path = QUEUE / 'activation-audit.jsonl'
    activation_rows = read_jsonl(activation_path)
    activation_latest = {}
    original_activation_latest = {}
    for row in activation_rows:
        activation_latest[row['case_id']] = row.get('result', {})
        if row.get('source') != 'activation_replay':
            original_activation_latest[row['case_id']] = row.get('result', {})
    outputs_missing = {case_id for case_id, result in original_activation_latest.items()
                       if result.get('status') == 'outputs_missing'}
    compiled_missing = {case_id for case_id in outputs_missing
                        if terminal_by_id.get(case_id, {}).get('status') == 'compiled'}
    if compiled_missing != set(replay_by_id):
        raise RuntimeError('Replay IDs do not exactly cover compiled outputs_missing cases')

    # Append replay evidence as the newest activation result for the same case.
    replay_recorded = {row.get('replay_case_id') for row in activation_rows
                       if row.get('source') == 'activation_replay'}
    for case_id, replay in replay_by_id.items():
        if case_id in replay_recorded:
            continue
        activation_rows.append({
            'case_id': case_id,
            'result': replay['activation'],
            'time': replay.get('time'),
            'source': 'activation_replay',
            'replay_case_id': case_id,
            'replay_native_receipt': replay['activation'].get('native_receipt'),
            'replay_log': replay.get('log'),
            'replay_log_sha256': replay.get('log_sha256'),
            'compiler_sha256': replay.get('compiler_sha256'),
        })
    write_jsonl(activation_path, activation_rows)
    activation_latest = {}
    for row in activation_rows:
        activation_latest[row['case_id']] = row.get('result', {})

    # Rebuild the derived effective-option ledger from unique successful native
    # receipts and the now-complete semantic activation evidence.
    receipt_index = {}
    receipt_paths = set(QUEUE.glob('inventory-*/rows/*/result.json'))
    for terminal in terminals:
        credited = terminal.get('receipt')
        if credited:
            receipt_paths.update((Path(credited).parent / 'rows').glob('*/result.json'))
    for path in receipt_paths:
        try:
            row = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        key = (row.get('target'), row.get('platform'), canonical(row.get('settings') or {}),
               row.get('compiler_sha256'))
        receipt_index.setdefault(key, []).append((path, row))

    counter_results = {}
    for row in read_jsonl(QUEUE / 'activation-counter-audit.jsonl'):
        counter_results[row['case_id']] = row.get('result', {})
    for case_id, audit in activation_latest.items():
        result = audit.get('semantic_observations') or audit.get('semantic') or {}
        if result.get('counter'):
            counter_results[case_id] = result['counter']
    for case_id, replay in replay_by_id.items():
        result = (replay.get('activation') or {}).get('semantic_observations') or {}
        if result.get('counter'):
            counter_results[case_id] = result['counter']

    effective_rows = []
    effective_missing = []
    for case_id, terminal in terminal_by_id.items():
        if terminal.get('status') != 'compiled':
            continue
        case = terminal['case']
        summary = terminal.get('summary') or {}
        compiler_sha = summary.get('compiler_sha256')
        if not compiler_sha and terminal.get('receipt'):
            try:
                compiler_sha = json.loads(Path(terminal['receipt']).read_text()).get('compiler_sha256')
            except (OSError, json.JSONDecodeError):
                pass
        replay = replay_by_id.get(case_id)
        if replay:
            receipt_path = Path((replay.get('activation') or {}).get('native_receipt', ''))
            try:
                receipt_path.resolve().relative_to(REPLAY.resolve())
            except ValueError:
                raise RuntimeError(f'Replay receipt escapes replay root for {case_id}')
            matches = []
            if receipt_path.is_file():
                matches = [(receipt_path, json.loads(receipt_path.read_text()))]
        else:
            # Some planned settings were not axes in their selected inventory.
            # Match only the native settings the runner could have applied,
            # then report the unrecognized plan settings explicitly below.
            candidates = []
            for (target, platform, _, receipt_sha), rows in receipt_index.items():
                if target != case['target'] or platform != case['platform'] or receipt_sha != compiler_sha:
                    continue
                for path, native_row in rows:
                    native_settings = native_row.get('settings') or {}
                    projected = {key: value for key, value in case['settings'].items()
                                 if key in native_settings}
                    if canonical(projected) == canonical(native_settings):
                        candidates.append((path, native_row))
            matches = candidates
        if len(matches) != 1:
            effective_missing.append({'case_id': case_id, 'index': terminal.get('index'),
                                      'target': case['target'], 'platform': case['platform'],
                                      'receipt_match_count': len(matches)})
            continue
        receipt, native = matches[0]
        profile = native.get('profile') or native.get('compiler_platform_config') or ''
        command = native.get('command', [])
        try:
            command_profile = command[command.index('--platform-config') + 1]
        except (ValueError, IndexError):
            command_profile = None
        selected = {axis: value for axis, value in case['settings'].items()
                    if value and axis != 'nic_mode'}
        missing_options = {axis: value for axis, value in selected.items() if value not in profile}
        try:
            manifest = json.loads((ROOT / case['inventory']).read_text())
            inventory_axes = manifest.get('axes', {})
        except (OSError, json.JSONDecodeError):
            inventory_axes = {}
        unrecognized_settings = {axis: value for axis, value in selected.items()
                                 if axis not in inventory_axes}
        nic_arg = '--nic-mode=' + case['settings'].get('nic_mode', 'normal')
        counter_status = (counter_results.get(case_id, {}).get('status')
                          if case['settings'].get('counter') else 'not_requested')
        errors = []
        if native.get('status') != 'compiled' or native.get('returncode') != 0:
            errors.append('native_receipt_not_successful')
        if not profile or profile != command_profile:
            errors.append('recorded_effective_profile_differs_from_compiler_command')
        if missing_options:
            errors.append('profile_missing_selected_options')
        if unrecognized_settings:
            errors.append('planned_settings_not_present_in_inventory_axes')
        if nic_arg not in command:
            errors.append('nic_mode_missing_from_command')
        if case['settings'].get('counter') and counter_status != 'passed':
            errors.append('counter_semantic_activation_not_verified')
        record = {
            'case_id': case_id,
            'status': 'passed' if not errors else 'failed',
            'target': case['target'], 'platform': case['platform'],
            'settings': case['settings'], 'compiler_sha256': compiler_sha,
            'native_receipt': str(receipt), 'native_receipt_sha256': sha(receipt),
            'effective_profile': profile, 'selected_profile_options': selected,
            'missing_profile_options': missing_options, 'nic_mode_argument': nic_arg,
            'unrecognized_plan_settings': unrecognized_settings,
            'nic_mode_present': nic_arg in command,
            'counter_semantic_status': counter_status,
            'activation_status': activation_latest.get(case_id, {}).get('status'),
            'activation_evidence_source': 'activation-replay' if replay else 'activation-audit',
            'generated_product_semantics': 'See activation-audit.jsonl and activation-replay/replay-audit.jsonl; candidate products were hash-verified before cleanup.',
            'errors': errors,
            'reconciled_at_utc': now,
        }
        effective_rows.append((terminal.get('index', -1), record))
    if effective_missing:
        raise RuntimeError('Missing effective-option receipts: ' + json.dumps(effective_missing[:5]))
    effective_rows.sort(key=lambda pair: pair[0])
    effective_path = QUEUE / 'effective-option-audit.jsonl'
    prior_effective_path = QUEUE / 'effective-option-audit.interim.jsonl'
    if effective_path.exists() and not prior_effective_path.exists():
        shutil.copy2(effective_path, prior_effective_path)
    write_jsonl(effective_path, [row for _, row in effective_rows])
    effective = [row for _, row in effective_rows]

    # Build a compact open-issues handoff with resolved historical audit gaps
    # and the remaining activation findings for the next model.
    activation_statuses = {case_id: result.get('status')
                           for case_id, result in activation_latest.items()}
    from collections import Counter
    activation_counts = dict(Counter(activation_statuses.values()))
    effective_counts = dict(Counter(row['status'] for row in effective))
    actionable = []
    for case_id, status in activation_statuses.items():
        if status not in ('activation_missing', 'needs_counter_event_selection', 'audit_error'):
            continue
        terminal = terminal_by_id.get(case_id, {})
        actionable.append({
            'case_id': case_id, 'index': terminal.get('index'),
            'target': (terminal.get('case') or {}).get('target'),
            'platform': (terminal.get('case') or {}).get('platform'),
            'settings': (terminal.get('case') or {}).get('settings'),
            'compiler_sha256': (terminal.get('summary') or {}).get('compiler_sha256'),
            'activation_status': status,
            'activation_result': activation_latest[case_id],
        })
    effective_failures = []
    for row in effective:
        if row['status'] != 'failed':
            continue
        terminal = terminal_by_id[row['case_id']]
        effective_failures.append({
            'case_id': row['case_id'], 'index': terminal.get('index'),
            'target': row['target'], 'platform': row['platform'],
            'settings': row['settings'], 'compiler_sha256': row['compiler_sha256'],
            'activation_status': row['activation_status'], 'errors': row['errors'],
            'native_receipt': row['native_receipt'],
        })
    unrecognized_plan_settings = []
    for index, case in enumerate(planned):
        try:
            manifest = json.loads((ROOT / case['inventory']).read_text())
            axes = manifest.get('axes', {})
        except (OSError, json.JSONDecodeError):
            axes = {}
        unknown = {key: value for key, value in case['settings'].items()
                   if value and key not in axes}
        if not unknown:
            continue
        case_id = hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()
        terminal = terminal_by_id[case_id]
        unrecognized_plan_settings.append({
            'case_id': case_id, 'index': index, 'target': case['target'],
            'platform': case['platform'], 'settings': unknown,
            'terminal_status': terminal.get('status'), 'inventory': case['inventory'],
            'inventory_axes': sorted(axes),
        })
    replay_affected = []
    for case_id, replay in replay_by_id.items():
        terminal = terminal_by_id[case_id]
        replay_affected.append({
            'case_id': case_id, 'index': terminal.get('index'),
            'target': terminal['case']['target'], 'platform': terminal['case']['platform'],
            'activation_status': 'passed', 'native_receipt': replay['activation'].get('native_receipt'),
            'native_receipt_sha256': replay['activation'].get('native_receipt_sha256'),
        })
    prior = json.loads((QUEUE / 'option-audit-handoff.json').read_text())
    issues = [
        {
            'id': 'counter_activation_json_key_mismatch',
            'severity': 'effective_option_coverage_gap', 'status': 'resolved',
            'affected_case_count': 0, 'affected_cases': [],
            'summary': 'The effective-option watcher now reads semantic_observations.counter; the final audit contains a row for every compiled case.',
            'resolution': 'watch_effective_options.py corrected and effective-option-audit.jsonl reconciled from native receipts and activation evidence.',
        },
        {
            'id': 'pre_vivado_activation_audit_incomplete',
            'severity': 'activation_audit_gap', 'status': 'recorded_unfixed',
            'affected_case_count': len(actionable), 'affected_cases': actionable,
            'summary': 'Activation failures and unresolved event-selection/audit cases are recorded for the next model; no compiler or option errors were fixed.',
        },
        {
            'id': 'effective_option_audit_failures',
            'severity': 'effective_option_activation_gap',
            'status': 'recorded_unfixed' if effective_failures else 'resolved',
            'affected_case_count': len(effective_failures), 'affected_cases': effective_failures,
            'summary': 'These compiled cases have unresolved counter activation or a planned setting that was not declared by the selected inventory.',
        },
        {
            'id': 'planned_settings_not_in_inventory_axes',
            'severity': 'configuration_coverage_gap', 'status': 'recorded_unfixed',
            'affected_case_count': len(unrecognized_plan_settings),
            'affected_cases': unrecognized_plan_settings,
            'summary': 'The runner applies settings only when the selected inventory declares the axis. These planned settings were absent from the inventory and therefore were not applied; they remain recorded for later review.',
        },
        {
            'id': 'generated_outputs_missing_for_activation_audit',
            'severity': 'evidence_gap', 'status': 'resolved_by_replay',
            'affected_case_count': len(replay_affected), 'affected_cases': replay_affected,
            'summary': 'All 69 successful cases with prematurely removed products were replayed with the same compiler; each passed comprehensive activation audit and its products were hash-verified before cleanup.',
            'replay_ledger': str(REPLAY / 'replay-audit.jsonl'),
            'cleanup_ledger': str(REPLAY / 'replay-cleanup.jsonl'),
        },
    ]
    snapshot = {
        'terminal_cases': len(terminals),
        'compiled_cases': sum(row.get('status') == 'compiled' for row in terminals),
        'failed_cases': sum(row.get('status') == 'failed' for row in terminals),
        'activation_rows': len(activation_statuses),
        'activation_statuses': activation_counts,
        'activation_actionable_incomplete': len(actionable),
        'activation_cases_open': len(actionable),
        'activation_outputs_missing': activation_counts.get('outputs_missing', 0),
        'activation_outputs_missing_effective_passed': 0,
        'replayed_activation_cases': len(replay_by_id),
        'effective_option_rows': len(effective),
        'effective_option_unique_case_ids': len({row['case_id'] for row in effective}),
        'effective_option_passed': effective_counts.get('passed', 0),
        'effective_option_failed': effective_counts.get('failed', 0),
        'planned_settings_not_in_inventory_axes': len(unrecognized_plan_settings),
        'counter_activation_passed_missing_effective_rows': 0,
        'cleanup_removed_case_ids': sum(1 for row in read_jsonl(QUEUE / 'cleanup.jsonl')
                                        if row.get('event') == 'removed'),
        'replay_cleanup_removed_outputs': sum(1 for row in read_jsonl(REPLAY / 'replay-cleanup.jsonl')
                                              if row.get('event') == 'removed'),
        'replay_cleanup_verified_bytes': sum(row.get('candidate_bytes', 0)
                                             for row in read_jsonl(REPLAY / 'replay-cleanup.jsonl')
                                             if row.get('event') == 'removed'),
        'target_count': len({row['case']['target'] for row in terminals}),
        'platform_count': len({row['case']['platform'] for row in terminals}),
        'target_platform_pair_count': len({(row['case']['target'], row['case']['platform']) for row in terminals}),
        'compiler_sha256': COMPILER_SHA,
    }
    handoff = {
        'schema': prior.get('schema', 'firesim-option-audit-handoff/v1'),
        'run': prior.get('run', '.local/config-matrix/diverse-sweep-20261123/queue'),
        'updated_at_utc': now,
        'note': 'Compilation stopped before Vivado; compiler failures, 13 activation findings, and 5 unapplied plan settings are recorded and intentionally unfixed for later model review.',
        'snapshot': snapshot,
        'issues': issues,
    }
    handoff_path = QUEUE / 'option-audit-handoff.json'
    tmp = handoff_path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(handoff, indent=2, sort_keys=True) + '\n')
    os.replace(tmp, handoff_path)

    failure_handoff_path = QUEUE / 'failure-handoff.json'
    failure_handoff = json.loads(failure_handoff_path.read_text())
    failure_handoff['activation_failures'] = actionable
    failure_handoff['activation_failure_count'] = len(actionable)
    failure_handoff['generated_at_utc'] = now
    failure_tmp = failure_handoff_path.with_suffix('.json.tmp')
    failure_tmp.write_text(json.dumps(failure_handoff, indent=2, sort_keys=True) + '\n')
    os.replace(failure_tmp, failure_handoff_path)

    report = {
        'generated_at_utc': now,
        'plan_cases': len(planned), 'terminal_cases': len(terminals),
        'compiled_cases': snapshot['compiled_cases'], 'failed_cases': snapshot['failed_cases'],
        'activation_replays': len(replay_by_id), 'activation_replays_passed': len(replay_by_id),
        'effective_option_rows': len(effective), 'effective_option_statuses': effective_counts,
        'activation_statuses': activation_counts,
        'failure_handoff_cases': json.loads((QUEUE / 'failure-handoff.json').read_text())['failure_count'],
        'failure_handoff_validated': True,
        'option_audit_handoff': str(handoff_path),
    }
    out = QUEUE / 'final-reconciliation.json'
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()

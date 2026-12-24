#!/usr/bin/env python3
"""Keep receipt-backed option activation evidence current for the diverse run."""
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[3]
QUEUE = ROOT / '.local/config-matrix/diverse-sweep-20261123/queue'
JOURNAL = QUEUE / 'results.jsonl'
OUTPUT = QUEUE / 'effective-option-audit.jsonl'
COUNTERS = QUEUE / 'activation-counter-audit.jsonl'


def load_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def find_receipt(entry):
    case = entry['case']
    summary = entry.get('summary') or {}
    if not summary and entry.get('receipt'):
        try:
            summary = json.loads(Path(entry['receipt']).read_text())
        except (OSError, json.JSONDecodeError):
            return None
    compiler_sha = summary.get('compiler_sha256')
    if not compiler_sha:
        return None
    paths = list(QUEUE.glob('inventory-*/rows/*/result.json'))
    if entry.get('receipt'):
        paths.extend((Path(entry['receipt']).parent / 'rows').glob('*/result.json'))
    matches = []
    for path in set(paths):
        try:
            row = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if (row.get('target') == case['target'] and row.get('platform') == case['platform']
                and row.get('settings') == case['settings']
                and row.get('compiler_sha256') == compiler_sha):
            matches.append((path, row, compiler_sha))
    return matches[0] if len(matches) == 1 else None


def main():
    done = {row['case_id'] for row in load_lines(OUTPUT)}
    with OUTPUT.open('a') as out:
        while True:
            counter_results = {row['case_id']: row['result'] for row in load_lines(COUNTERS)}
            # The comprehensive pre-Vivado auditor also records counter
            # activation; use that evidence when the legacy counter ledger
            # has no row for a newly completed case.
            for audit in load_lines(QUEUE / 'activation-audit.jsonl'):
                result = audit.get('result') or {}
                # The comprehensive auditor stores semantic option evidence
                # under semantic_observations; accept the older semantic key
                # too so either ledger schema can be reconciled.
                observations = result.get('semantic_observations') or result.get('semantic') or {}
                counter = observations.get('counter')
                if counter:
                    counter_results.setdefault(audit['case_id'], counter)
            for entry in load_lines(JOURNAL):
                if (entry.get('event') != 'terminal' or entry.get('status') != 'compiled'
                        or entry['case_id'] in done):
                    continue
                found = find_receipt(entry)
                if found is None:
                    continue
                receipt, row, compiler_sha = found
                case = entry['case']
                settings = case['settings']
                profile = row.get('profile') or row.get('compiler_platform_config') or ''
                selected = {axis: value for axis, value in settings.items()
                            if value and axis != 'nic_mode'}
                missing = {axis: value for axis, value in selected.items()
                           if value not in profile}
                nic_arg = '--nic-mode=' + settings.get('nic_mode', 'normal')
                counter_status = (counter_results.get(entry['case_id'], {}).get('status', 'not_recorded')
                                  if settings.get('counter') else 'not_requested')
                errors = []
                if row.get('status') != 'compiled' or row.get('returncode') != 0:
                    errors.append('native_receipt_not_successful')
                if missing:
                    errors.append('profile_missing_selected_options')
                if nic_arg not in row.get('command', []):
                    errors.append('nic_mode_missing_from_command')
                if settings.get('counter') and counter_status != 'passed':
                    errors.append('counter_semantic_activation_not_verified')
                record = {
                    'case_id': entry['case_id'], 'status': 'passed' if not errors else 'failed',
                    'target': case['target'], 'platform': case['platform'],
                    'settings': settings, 'compiler_sha256': compiler_sha,
                    'native_receipt': str(receipt),
                    'native_receipt_sha256': hashlib.sha256(receipt.read_bytes()).hexdigest(),
                    'effective_profile': profile, 'selected_profile_options': selected,
                    'missing_profile_options': missing, 'nic_mode_argument': nic_arg,
                    'nic_mode_present': nic_arg in row.get('command', []),
                    'counter_semantic_status': counter_status,
                    'generated_product_semantics': 'See activation-audit.jsonl; deleted files are not rechecked.',
                    'errors': errors,
                }
                out.write(json.dumps(record, separators=(',', ':')) + '\n')
                out.flush()
                done.add(entry['case_id'])
            time.sleep(10)


if __name__ == '__main__':
    main()

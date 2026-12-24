#!/usr/bin/env python3
"""Replay successful cases whose generated products were cleaned too early."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / '.local/config-matrix'
QUEUE = BASE / 'diverse-sweep-20261123/queue'
REPLAY = QUEUE / 'activation-replay'
JOURNAL = QUEUE / 'results.jsonl'
AUDIT = REPLAY / 'replay-audit.jsonl'
COMPILER = BASE / 'cospike-empty-control-integration-v2-20261123/goldengate-circt-89e450c05a04966caaa2fd35e26b37443bfd4cc65abecdb4f8bec4c2c435c0be'
COMPILER_SHA = '89e450c05a04966caaa2fd35e26b37443bfd4cc65abecdb4f8bec4c2c435c0be'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def append(stream, record):
    stream.write(json.dumps(record, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def selected_inventory(case):
    path = ROOT / case['inventory']
    if case['settings'].get('counter'):
        reference = case.get('counter_activation_reference')
        if not reference and case['target'] in ('chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig'):
            reference = 'tacit-observer-inventory-20261123/inventory.json'
        if reference:
            path = BASE / reference
    return path


def run_one(case, case_id, index):
    inventory = selected_inventory(case)
    manifest = json.loads(inventory.read_text())
    if manifest.get('library_top_module'):
        runner = 'control_matrix.py'
    elif 'constellation' in str(inventory):
        runner = 'constellation_matrix.py'
    elif 'unit-observer' in str(inventory):
        runner = 'unit_observer_run.py'
    else:
        runner = 'chipyard_matrix.py'

    inventory_sha = digest(inventory)
    out = REPLAY / ('inventory-' + inventory_sha[:16])
    out.mkdir(parents=True, exist_ok=True)
    source_inputs = inventory.parent / 'inputs'
    destination = out / 'inputs'
    if source_inputs.is_dir() and not destination.exists():
        shutil.copytree(source_inputs, destination)

    cmd = [sys.executable, str(ROOT / 'automation/config_matrix' / runner), 'run',
           '--inventory', str(inventory), '--compiler', str(COMPILER), '--output', str(out),
           '--target', case['target'], '--platform', case['platform'], '--baseline', '--jobs', '1',
           '--compile-timeout', '604800', '--elaboration-timeout', '604800']
    for axis, value in case['settings'].items():
        if axis in manifest['axes']:
            cmd.extend(['--axis', axis + '=' + value])
    log = REPLAY / (case_id + '.log')
    summary_path = out / 'summary.json'
    summary_path.unlink(missing_ok=True)
    with log.open('w') as stream:
        proc = subprocess.run(cmd, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    result = {
        'event': 'replay_terminal', 'case_id': case_id, 'index': index, 'case': case,
        'returncode': proc.returncode, 'command': cmd, 'log': str(log),
        'log_sha256': digest(log), 'summary': summary,
        'compiler_sha256': summary.get('compiler_sha256'),
    }
    if proc.returncode != 0 or summary.get('counts') != {'compiled': 1}:
        result['status'] = 'failed'
        result['failure_summary'] = summary.get('counts', {})
        return result

    # Keep the comprehensive auditors scoped to this replay receipt set, so
    # same-case receipts from the original sweep cannot make matching ambiguous.
    sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
    sys.path.insert(0, str(BASE / 'ledger-only-20261123'))
    import audit_diverse_activation
    import audit_diverse_options
    audit_diverse_activation.QUEUE = REPLAY
    audit_diverse_options.QUEUE = REPLAY
    entry = {'event': 'terminal', 'case_id': case_id, 'index': index,
             'case': case, 'status': 'compiled', 'summary': summary}
    activation = audit_diverse_options.audit(entry)
    result['status'] = 'compiled'
    result['activation'] = activation
    matches = list(out.glob('rows/*/result.json'))
    if len(matches) == 1:
        receipt = matches[0]
        result['native_receipt'] = str(receipt)
        result['native_receipt_sha256'] = digest(receipt)
        candidate = receipt.parent / 'candidate'
        if activation.get('status') in ('passed', 'not_applicable') and candidate.is_dir():
            result['candidate_bytes'] = sum(p.stat().st_size for p in candidate.rglob('*') if p.is_file())
            result['products'] = json.loads(receipt.read_text()).get('products', {})
            result['candidate_removed'] = True
            shutil.rmtree(candidate)
        else:
            result['candidate_removed'] = False
    else:
        result['receipt_match_count'] = len(matches)
        result['candidate_removed'] = False
    return result


def main():
    if digest(COMPILER) != COMPILER_SHA:
        raise RuntimeError('Compiler digest changed')
    REPLAY.mkdir(parents=True, exist_ok=True)
    journal_rows = [json.loads(s) for s in JOURNAL.read_text().splitlines() if s.strip()]
    terminal = {x['case_id']: x for x in journal_rows if x.get('event') == 'terminal'}
    activation = {}
    for line in (QUEUE / 'activation-audit.jsonl').read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        activation[row['case_id']] = row.get('result', {})
    existing = set()
    if AUDIT.exists():
        existing = {json.loads(s)['case_id'] for s in AUDIT.read_text().splitlines() if s.strip()}
    cases = [row for case_id, row in terminal.items()
             if row.get('status') == 'compiled'
             and activation.get(case_id, {}).get('status') == 'outputs_missing'
             and case_id not in existing]
    with AUDIT.open('a') as out:
        for row in cases:
            try:
                result = run_one(row['case'], row['case_id'], row.get('index'))
            except Exception as error:
                result = {'event': 'replay_terminal', 'case_id': row['case_id'],
                          'index': row.get('index'), 'case': row['case'],
                          'status': 'replay_error', 'error': repr(error)}
            append(out, result)
            print(row.get('index'), result.get('status'),
                  (result.get('activation') or {}).get('status', result.get('error', '')), flush=True)
    print('replayed', len(cases), 'cases; ledger', AUDIT, flush=True)


if __name__ == '__main__':
    main()

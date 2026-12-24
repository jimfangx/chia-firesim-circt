#!/usr/bin/env python3
"""Retire older failed candidate outputs when the diverse sweep retries a case."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / '.local/config-matrix'
QUEUE = BASE / 'diverse-sweep-20261123/queue'
JOURNAL = QUEUE / 'results.jsonl'
LEDGER = BASE / 'ledger-only-20261123/historical-output-cleanup.jsonl'


def case_key(target, platform, settings):
    return target, platform, json.dumps(settings or {}, sort_keys=True, separators=(',', ':'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def append(stream, record):
    stream.write(json.dumps(record, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def main():
    if LEDGER.exists():
        done = {x['receipt'] for x in map(json.loads, LEDGER.read_text().splitlines())
                if x.get('event') == 'removed_superseded_failure'}
    else:
        done = set()
    with LEDGER.open('a') as ledger:
        while True:
            latest = {}
            for entry in map(json.loads, JOURNAL.read_text().splitlines()):
                if entry.get('event') != 'terminal' or entry.get('status') != 'failed':
                    continue
                case = entry['case']
                key = case_key(case['target'], case['platform'], case['settings'])
                if key not in latest or entry['time'] > latest[key]['time']:
                    latest[key] = entry

            for receipt in BASE.glob('**/rows/*/result.json'):
                if receipt.is_relative_to(QUEUE):
                    continue
                key = str(receipt)
                if key in done:
                    continue
                try:
                    row = json.loads(receipt.read_text())
                except (OSError, json.JSONDecodeError):
                    continue
                if row.get('status') not in ('compile_failed', 'elaboration_failed'):
                    continue
                case_id = case_key(row.get('target'), row.get('platform'), row.get('settings'))
                newer = latest.get(case_id)
                if not newer or receipt.stat().st_mtime >= newer['time']:
                    continue
                candidate = receipt.parent / 'candidate'
                if (not candidate.is_dir() or candidate.is_symlink()
                        or candidate.resolve().parent != receipt.parent.resolve()):
                    continue
                try:
                    candidate.resolve().relative_to(BASE.resolve())
                except ValueError:
                    continue
                size = sum(p.stat().st_size for p in candidate.rglob('*') if p.is_file())
                receipt_sha = digest(receipt)
                record = {'event': 'planned_superseded_failure', 'receipt': key,
                          'receipt_sha256': receipt_sha, 'case': case_id,
                          'old_compiler_sha256': row.get('compiler_sha256'),
                          'newer_failed_run': newer['case_id'], 'candidate': str(candidate),
                          'candidate_bytes': size}
                append(ledger, record)
                shutil.rmtree(candidate)
                append(ledger, {'event': 'removed_superseded_failure', 'receipt': key,
                                'receipt_sha256': receipt_sha, 'candidate_bytes': size,
                                'newer_failed_run': newer['case_id']})
                done.add(key)
            time.sleep(30)


if __name__ == '__main__':
    main()

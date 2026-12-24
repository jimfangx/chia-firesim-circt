#!/usr/bin/env python3
"""Ledger and remove retired matrix outputs, retaining each case's latest failure."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / '.local/config-matrix'
ACTIVE = BASE / 'diverse-sweep-20261123/queue'
LEDGER = BASE / 'ledger-only-20261123/historical-output-cleanup.jsonl'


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


def inside(path, parent):
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def case_key(row):
    return (row.get('target'), row.get('platform'),
            json.dumps(row.get('settings', {}), sort_keys=True, separators=(',', ':')))


def main():
    done = set()
    if LEDGER.exists():
        done = {x['receipt'] for x in map(json.loads, LEDGER.read_text().splitlines())
                if x.get('event') in ('removed_success', 'removed_old_failure')}
    results = []
    for receipt in BASE.glob('**/rows/*/result.json'):
        if inside(receipt, ACTIVE):
            continue
        try:
            row = json.loads(receipt.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if row.get('status') in ('compile_failed', 'elaboration_failed'):
            results.append((receipt, row))
    latest_failure = {}
    for receipt, row in results:
        key = case_key(row)
        if key not in latest_failure or receipt.stat().st_mtime > latest_failure[key][0].stat().st_mtime:
            latest_failure[key] = (receipt, row)

    with LEDGER.open('a') as ledger:
        # Remove only failed candidates whose receipt predates the latest failure
        # for the same target, platform, and full option selection.
        for receipt, row in latest_failure.values():
            append(ledger, {'event': 'retained_latest_failure', 'receipt': str(receipt),
                            'receipt_sha256': digest(receipt), 'case': case_key(row),
                            'compiler_sha256': row.get('compiler_sha256'),
                            'candidate_retained': (receipt.parent / 'candidate').is_dir()})
        for receipt, row in results:
            if latest_failure[case_key(row)][0] == receipt:
                continue
            candidate = receipt.parent / 'candidate'
            key = str(receipt)
            if key in done or not candidate.is_dir() or candidate.is_symlink():
                continue
            if not inside(candidate, BASE) or candidate.resolve().parent != receipt.parent.resolve():
                continue
            size = sum(p.stat().st_size for p in candidate.rglob('*') if p.is_file())
            receipt_sha = digest(receipt)
            append(ledger, {'event': 'planned_old_failure', 'receipt': key,
                            'receipt_sha256': receipt_sha, 'case': case_key(row),
                            'compiler_sha256': row.get('compiler_sha256'),
                            'candidate': str(candidate), 'candidate_bytes': size,
                            'latest_failure_receipt': str(latest_failure[case_key(row)][0])})
            shutil.rmtree(candidate)
            append(ledger, {'event': 'removed_old_failure', 'receipt': key,
                            'receipt_sha256': receipt_sha, 'candidate_bytes': size})
            done.add(key)

        # Successful compiler outputs are disposable once the receipt and each
        # declared product hash are confirmed. Keep receipts, logs, and inputs.
        for receipt in BASE.glob('**/rows/*/result.json'):
            if inside(receipt, ACTIVE):
                continue
            key = str(receipt)
            if key in done:
                continue
            try:
                row = json.loads(receipt.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            if row.get('status') != 'compiled' or row.get('returncode') != 0:
                continue
            if not row.get('compiler_sha256') or not row.get('products'):
                continue
            candidate = receipt.parent / 'candidate'
            if not candidate.is_dir() or candidate.is_symlink():
                continue
            if not inside(candidate, BASE) or candidate.resolve().parent != receipt.parent.resolve():
                continue
            products = row['products']
            valid = True
            for name, expected in products.items():
                path = candidate / name
                try:
                    path.resolve().relative_to(candidate.resolve())
                    if not path.is_file() or path.is_symlink() or digest(path) != expected:
                        valid = False
                        break
                except (OSError, ValueError):
                    valid = False
                    break
            if not valid:
                continue
            size = sum(p.stat().st_size for p in candidate.rglob('*') if p.is_file())
            receipt_sha = digest(receipt)
            append(ledger, {'event': 'planned_success', 'receipt': key,
                            'receipt_sha256': receipt_sha, 'target': row.get('target'),
                            'platform': row.get('platform'), 'settings': row.get('settings'),
                            'compiler_sha256': row.get('compiler_sha256'),
                            'products': products, 'candidate': str(candidate),
                            'candidate_bytes': size, 'product_hashes_verified': True})
            shutil.rmtree(candidate)
            append(ledger, {'event': 'removed_success', 'receipt': key,
                            'receipt_sha256': receipt_sha, 'candidate_bytes': size})
            done.add(key)
    print('cleanup ledger:', LEDGER)


if __name__ == '__main__':
    main()

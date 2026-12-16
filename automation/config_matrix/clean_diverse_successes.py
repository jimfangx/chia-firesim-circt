#!/usr/bin/env python3
"""Retire completed compilation outputs after their receipts and audits are saved."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

QUEUE = Path(__file__).resolve().parents[2] / '.local/config-matrix/diverse-sweep-20261123/queue'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    output = QUEUE / 'cleanup.jsonl'
    done = set()
    if output.exists():
        done = {json.loads(line)['case_id'] for line in output.read_text().splitlines()
                if json.loads(line)['event'] == 'removed'}
    with output.open('a') as ledger:
        while True:
            audits = {}
            audit_path = QUEUE / 'activation-audit.jsonl'
            if audit_path.exists():
                audits = {a['case_id']: a['result']['status']
                          for a in map(json.loads, audit_path.read_text().splitlines())}
            for entry in map(json.loads, (QUEUE / 'results.jsonl').read_text().splitlines()):
                if entry.get('event') != 'terminal' or entry.get('status') != 'compiled' or entry['case_id'] in done:
                    continue
                if audits.get(entry['case_id']) not in ('passed', 'not_applicable'):
                    continue
                case = entry['case']
                matches = []
                for path in QUEUE.glob('inventory-*/rows/*/result.json'):
                    row = json.loads(path.read_text())
                    if row.get('target') == case['target'] and row.get('platform') == case['platform'] and row.get('settings') == case['settings'] and row.get('compiler_sha256') == entry.get('summary', {}).get('compiler_sha256'):
                        matches.append((path, row))
                if len(matches) != 1:
                    continue
                receipt, row = matches[0]
                candidate = receipt.parent / 'candidate'
                if not candidate.is_dir() or candidate.resolve() != candidate:
                    continue
                if any(not (candidate / name).is_file() or digest(candidate / name) != sha
                       for name, sha in row['products'].items()):
                    continue
                record = {'event': 'planned', 'case_id': entry['case_id'], 'receipt': str(receipt),
                          'receipt_sha256': digest(receipt), 'products': row['products'],
                          'activation': audits[entry['case_id']], 'candidate': str(candidate)}
                ledger.write(json.dumps(record) + '\n')
                ledger.flush()
                os.fsync(ledger.fileno())
                shutil.rmtree(candidate)
                ledger.write(json.dumps({'event': 'removed', 'case_id': entry['case_id']}) + '\n')
                ledger.flush()
                os.fsync(ledger.fileno())
                done.add(entry['case_id'])
            time.sleep(30)


if __name__ == '__main__':
    main()

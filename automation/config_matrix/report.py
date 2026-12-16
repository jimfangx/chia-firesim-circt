#!/usr/bin/env python3
"""Verify recorded artifacts and summarize coverage against a frozen inventory."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path

import matrix


def assess(row, target, manifest):
    schema = row.get('input_schema')
    if schema not in (2, matrix.INPUT_SCHEMA):
        return None, 'legacy evidence without frozen blackbox resource inputs/outputs'
    if row.get('frontend_sha256') != manifest['frontend_sha256']:
        return None, 'different frontend'
    source = Path(row['input_dir'])
    expected = matrix.input_identity(manifest, target, schema)
    if source.name != expected:
        return None, 'different source snapshot or Config composition'
    frontend = json.loads((source / 'result.json').read_text())
    if schema == 2 and frontend.get('resources'):
        return None, 'external RTL snapshot predates mirrored FIRRTL annotation relocation'
    if frontend['configs'] != target['configs'] or frontend['target'] != target['name']:
        return None, 'different target composition'
    if row['inputs'] != frontend['products']:
        return 'invalid_evidence', 'input hashes differ from elaboration receipt'
    if any(not (source / p).is_file() or matrix.digest(source / p) != h for p, h in row['inputs'].items()):
        return 'invalid_evidence', 'input artifact modified or missing'
    if row['status'] in ('compiled', 'adaptation_failed'):
        error = matrix.adaptation_error(source)
        if error:
            return 'adaptation_failed', error
    if row['status'] == 'compiled':
        candidate = Path(row['_receipt']).parent / 'candidate'
        products, error = matrix.complete_files(candidate, row['platform'])
        if error or products != row['products']:
            return 'invalid_evidence', error or 'output hashes changed'
    return row['status'], None


def report(args):
    manifest = json.loads(args.inventory.read_text())
    compiler_hash = matrix.digest(args.compiler)
    targets = {t['name']: t for t in manifest['targets'] if t['eligibility'] != 'excluded'}
    by_setting = defaultdict(list)
    rejected = []
    receipts = sorted({p.resolve() for root in args.results for p in root.glob('rows/*/result.json')})
    for receipt in receipts:
        row = json.loads(receipt.read_text())
        if row.get('compiler_sha256') != compiler_hash:
            rejected.append({'receipt': str(receipt), 'reason': 'different compiler'})
            continue
        target = targets.get(row['target'])
        if target is None or row['platform'] not in manifest['platforms']:
            rejected.append({'receipt': str(receipt), 'reason': 'target/platform outside this inventory'})
            continue
        if set(row['settings']) != set(manifest['axes']) or any(
                v not in manifest['axes'][k] for k, v in row['settings'].items()):
            rejected.append({'receipt': str(receipt), 'reason': 'settings outside this inventory'})
            continue
        row['_receipt'] = str(receipt)
        try:
            status, reason = assess(row, target, manifest)
        except (OSError, ValueError, KeyError) as error:
            status, reason = 'invalid_evidence', str(error)
        if status is None:
            rejected.append({'receipt': str(receipt), 'reason': reason})
            continue
        key = (row['target'], row['platform'], matrix.identity(row['settings']))
        by_setting[key].append({'status': status, 'reason': reason, 'receipt': str(receipt)})
    cells = defaultdict(Counter)
    evidence = []
    for (target, platform, setting), records in by_setting.items():
        statuses = {r['status'] for r in records}
        status = next(iter(statuses)) if len(statuses) == 1 else 'inconsistent'
        cells[target, platform][status] += 1
        evidence.append({'target': target, 'platform': platform, 'setting_id': setting,
                         'status': status, 'receipts': records})
    profiles = math.prod(map(len, manifest['axes'].values()))
    table = []
    totals = Counter()
    for target in targets:
        for platform in manifest['platforms']:
            counts = cells[target, platform]
            unattempted = profiles - sum(counts.values())
            totals.update(counts)
            totals['untested'] += unattempted
            table.append({'target': target, 'platform': platform, 'profiles': profiles,
                          'compiled': counts['compiled'], 'compile_failed': counts['compile_failed'],
                          'elaboration_failed': counts['elaboration_failed'],
                          'adaptation_failed': counts['adaptation_failed'],
                          'platform_unresolved': counts['platform_unresolved'],
                          'invalid_evidence': counts['invalid_evidence'], 'inconsistent': counts['inconsistent'],
                          'untested': unattempted})
    result = {'inventory': str(args.inventory.resolve()), 'inventory_sha256': matrix.digest(args.inventory),
              'compiler': str(args.compiler.resolve()), 'compiler_sha256': compiler_hash,
              'scope': manifest['scope'], 'planned_rows': manifest['planned_rows'],
              'counts': dict(totals), 'full_matrix_complete': totals['compiled'] == manifest['planned_rows'],
              'cells': table, 'evidence': evidence, 'excluded_evidence': rejected}
    args.output.mkdir(parents=True, exist_ok=True)
    matrix.write_json(args.output / 'coverage.json', result)
    with (args.output / 'coverage.csv').open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    print(json.dumps({k: v for k, v in result.items() if k not in ('cells', 'evidence', 'excluded_evidence')}, indent=2))
    return 0 if result['full_matrix_complete'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--results', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    return report(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())

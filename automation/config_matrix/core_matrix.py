#!/usr/bin/env python3
"""Plan a reduced FireSim sweep and credit passing receipts by logical case."""

import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path

AXES = ('memory', 'counter', 'asserts', 'prints', 'ram', 'threading', 'ila', 'nic_mode')
LEVEL_COUNTS = (15, 3, 2, 2, 2, 2, 6, 2)
AUDITS = (
    'spi-all540-final-audit-20261122/verification.json',
    'tacit-observer-first24-20261123/all24-verification.json',
    'tacit-current-platform-baselines-20261123/all20-verification.json',
    'radiance-all10-qualified-audit-20261123/verification.json',
    'ara-original-resource-F2-baselines-20261123/product-verification.json',
    'constellation-all1040-final-audit-v2-20261122/verification.json',
)
COSPIKE_AUDIT = 'cospike-empty-control-other-platforms-20261123/all10-verification.json'
FULL_RTL_AUDITS = {
    'tacit-observer-first24-20261123/all24-verification.json',
    'radiance-all10-qualified-audit-20261123/verification.json',
}


def read(path):
    data = path.read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def core_cases(targets, platforms):
    defaults = (0,) * len(AXES)
    for target_index, target in enumerate(targets):
        for platform_index, platform in enumerate(platforms):
            yield target, platform, defaults
            shift = (target_index + platform_index) % 6
            for memory in range(15):
                ila = (memory + shift) % 6
                a, p, r, t, n = [
                    (ila & 1) ^ ((memory & mask).bit_count() % 2) for mask in (2, 4, 8, 3, 5)
                ]
                options = (memory, (memory + ila) % 3, a, p, r, t, ila, n)
                if options != defaults:
                    yield target, platform, options


def coverage(case):
    target, platform, options = case
    if not any(options):
        yield 'baseline', target, platform
    for index, value in enumerate(options):
        yield 'level', target, platform, index, value
    for left, right in itertools.combinations(range(len(options)), 2):
        pair = (left, options[left], right, options[right])
        yield 'target_pair', target, *pair
        yield 'platform_pair', platform, *pair


def verify_design(cases, target_count, platform_count):
    obligations = {token for case in cases for token in coverage(case)}
    pair_count = sum(a * b for a, b in itertools.combinations(LEVEL_COUNTS, 2))
    counts = collections.Counter(token[0] for token in obligations)
    expected = {
        'baseline': target_count * platform_count,
        'level': target_count * platform_count * sum(LEVEL_COUNTS),
        'target_pair': target_count * pair_count,
        'platform_pair': platform_count * pair_count,
    }
    if counts != expected:
        raise ValueError(f'Coverage error: expected {expected}, got {dict(counts)}')
    return obligations


def logical_case(row, inventory):
    target, platform = row.get('target'), row.get('platform')
    settings = row.get('settings', {})
    axes = inventory['axes']
    if (
        platform not in inventory['platforms']
        or any(settings.get(axis) not in axes[axis] for axis in AXES)
        or any(settings[axis] != '' for axis in set(settings) - set(AXES))
    ):
        return None
    profile = '_'.join([
        *(settings[axis] for axis in AXES if axis != 'nic_mode' and settings[axis]),
        inventory['platforms'][platform],
    ])
    if row.get('compiler_platform_config', row.get('profile')) != profile:
        return None
    return target, platform, tuple(axes[axis].index(settings[axis]) for axis in AXES)


def sealed_passes(results):
    seals = {}
    for rel in AUDITS:
        path = results / rel
        if not path.is_file():
            continue
        report, digest = read(path)
        if not report.get('status', '').startswith('passed_'):
            continue
        for row in report.get('rows', []):
            native_sha = row.get('native_receipt_sha256')
            if native_sha and row.get('native_SDK_resources_full_RTL_status', 'passed') == 'passed':
                seals[native_sha] = {'audit': rel, 'audit_sha256': digest, 'checks': report['status']}
    return seals


def native_receipts(results):
    for cohort in sorted(results.iterdir()):
        if not cohort.is_dir() or cohort.is_symlink():
            continue
        yield from (cohort / 'rows').glob('*/result.json')
        for child in ('rocket', 'shuttle-other8'):
            yield from (cohort / child / 'rows').glob('*/result.json')


def credit(results, inventory, targets, compiler):
    seals = sealed_passes(results)
    native, audited, current = {}, {}, {}
    for path in native_receipts(results):
        try:
            row, digest = read(path)
        except (FileNotFoundError, json.JSONDecodeError):
            continue  # Unfinished receipt.
        if (
            row.get('target') not in targets or row.get('status') != 'compiled'
            or row.get('returncode') != 0 or not row.get('products')
            or row.get('row_id') != path.parent.name
        ):
            continue
        case = logical_case(row, inventory)
        if case is None:
            continue
        record = {
            'receipt': str(path.relative_to(results)), 'receipt_sha256': digest,
            'compiler_sha256': row['compiler_sha256'], 'frontend_sha256': row['frontend_sha256'],
            'input_sha256': row['inputs'],
        }
        native[case] = record
        if digest in seals:
            record = {**record, **seals[digest]}
            audited[case] = record
            if (
                record['audit'] in FULL_RTL_AUDITS
                and row['compiler_sha256'] == compiler
                and row['frontend_sha256'] == inventory['frontend_sha256']
            ):
                current[case] = record
    report, digest = read(results / COSPIKE_AUDIT)
    if report['status'].startswith('passed_independent_'):
        for evidence in report['rows']:
            if evidence['classification'] != 'passed_native_SDK_resources_full_RTL':
                continue
            path = Path(evidence['native_receipt'])
            receipt, receipt_sha = read(path)
            if receipt_sha != evidence['native_receipt_sha256']:
                raise ValueError(f'Cospike receipt changed: {path}')
            if receipt['target'] not in targets or any(
                receipt[field] != 0 for field in ('native_returncode', 'SDK_returncode', 'RTL_returncode')
            ):
                continue
            case = receipt['target'], receipt['platform'], (0,) * len(AXES)
            record = {
                'receipt': str(path.relative_to(results)), 'receipt_sha256': receipt_sha,
                'compiler_sha256': report['compiler_sha256'], 'audit': COSPIKE_AUDIT,
                'audit_sha256': digest, 'checks': report['status'],
            }
            native[case] = audited[case] = record
            if report['compiler_sha256'] == compiler:
                current[case] = record
    return native, audited, current


def remaining_cases(cases, obligations, prior):
    # Credit valid old cases even if their options differ from the original
    # sample. Fill missing coverage using the original sample as a fallback.
    missing = obligations.copy()
    reused = []
    for case in sorted(prior):
        covered = missing.intersection(coverage(case))
        if covered:
            missing.difference_update(covered)
            reused.append(case)
    remaining = []
    for case in cases:
        covered = missing.intersection(coverage(case))
        if covered:
            missing.difference_update(covered)
            remaining.append(case)
    if missing:
        raise ValueError(f'{len(missing)} coverage requirements unfilled')
    return reused, remaining


def write_plan(path, cases, evidence, inventory):
    with path.open('w') as stream:
        for target, platform, options in cases:
            row = {
                'target': target, 'platform': platform,
                'settings': {axis: inventory['axes'][axis][i] for axis, i in zip(AXES, options)},
            }
            if (target, platform, options) in evidence:
                row['prior_pass'] = evidence[(target, platform, options)]
            stream.write(json.dumps(row, separators=(',', ':')) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--results', required=True, type=Path)
    parser.add_argument('--compiler-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    inventory, inventory_sha = read(args.inventory)
    if tuple(len(inventory['axes'][axis]) for axis in AXES) != LEVEL_COUNTS:
        raise ValueError('Unexpected core matrix axis sizes')
    targets = [row['name'] for row in inventory['targets'] if row['eligibility'] != 'excluded']
    platforms = list(inventory['platforms'])
    if len(set(targets)) != len(targets) or len(platforms) < 6:
        raise ValueError('Unexpected targets or platforms')
    cases = list(core_cases(targets, platforms))
    obligations = verify_design(cases, len(targets), len(platforms))
    native, audited, current = credit(args.results.resolve(), inventory, set(targets), args.compiler_sha256)
    args.output.mkdir(parents=True, exist_ok=True)
    fixed = set(cases)
    reuse_current, pending_current = remaining_cases(cases, obligations, current)
    reuse_native, pending_native = remaining_cases(cases, obligations, native)
    write_plan(args.output / 'core.jsonl', cases, native, inventory)
    write_plan(args.output / 'pending-current.jsonl', pending_current, {}, inventory)
    write_plan(args.output / 'current-credit.jsonl', reuse_current, current, inventory)
    write_plan(args.output / 'pending-historical-native.jsonl', pending_native, {}, inventory)
    write_plan(args.output / 'historical-native-credit.jsonl', reuse_native, native, inventory)
    write_plan(args.output / 'historical-audited-credit.jsonl', sorted(fixed & audited.keys()), audited, inventory)
    summary = {
        'inventory': str(args.inventory.resolve()), 'inventory_sha256': inventory_sha,
        'compiler_sha256': args.compiler_sha256, 'target_count': len(targets), 'platform_count': len(platforms),
        'core_cases': len(cases), 'coverage_obligations': len(obligations),
        'historical_native_logical_matches': len(fixed & native.keys()),
        'historical_independent_audit_logical_matches': len(fixed & audited.keys()),
        'current_qualified_matches': len(fixed & current.keys()),
        'current_passes_used_for_coverage': len(reuse_current),
        'historical_native_passes_used_for_coverage': len(reuse_native),
        'pending_after_current_credit': len(pending_current),
        'pending_after_historical_native_credit': len(pending_native),
        'scope': 'Historical receipts record coverage under their own compiler and frontend epochs. '
                 'Current credit requires positive audit evidence for the nominated compiler. '
                 'Platform incompatibilities, extra axes, and higher-order targeted cases require separate review.',
    }
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()

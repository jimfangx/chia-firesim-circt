#!/usr/bin/env python3
"""Replicate each platform option recipe across independent design inputs."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations, product
import json
from pathlib import Path

from platform_coverage_plan import jsonl, load, row_key


TACIT = ('chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig')
SPI = 'chipyard.SmallSPIFlashRocketConfig'
BOOM = 'chipyard.SmallBoomV4Config'
OPTION_COVERAGE = 'platform_option_pairs'
OBSERVER_INVENTORIES = {
    **dict.fromkeys(TACIT, 'tacit-observer-inventory-20261123/inventory.json'),
    SPI: 'spi-cs-observer-20261122/inventory.json',
}
TARGETS = (*TACIT, SPI, BOOM)


def settings_key(settings):
    return tuple(sorted(settings.items()))


def verify_option_coverage(assignments, recipes, levels, platforms):
    for platform in platforms:
        source = recipes[platform]
        if len(source) != 90:
            raise ValueError(f'Expected 90 option recipes on {platform}')
        for options in source:
            replica = assignments[platform, options]
            if len(replica) != 2 or len(replica.intersection(TACIT)) != 1:
                raise ValueError(f'Insufficiently independent replication on {platform}: {options}')
        # Explicitly check the covered pairs after losing each design or
        # all of either source family.
        excluded_sets = [{target} for target in TARGETS] + [set(TACIT), {SPI, BOOM}]
        for excluded in excluded_sets:
            remaining = [dict(key) for key in source if assignments[platform, key] - excluded]
            for a, b in combinations(levels, 2):
                covered = {(row[a], row[b]) for row in remaining}
                if covered != set(product(levels[a], levels[b])):
                    raise ValueError(f'Loss of {sorted(excluded)} would leave an option coverage gap on {platform}')


def main(args):
    inventory = load(args.inventory)
    summary = load(args.parent / 'summary.json')
    axes, platforms = inventory['axes'], list(inventory['platforms'])
    defaults = {axis: values[0] for axis, values in axes.items()}
    original = jsonl(args.parent / 'pending.jsonl') + jsonl(args.parent / 'credited.jsonl')
    selected, baselines, recipes = {}, {}, defaultdict(set)
    for row in original:
        key = row_key(row)
        if row['settings'] == defaults and row['target'] in TARGETS:
            baselines[row['target'], row['platform']] = row
        if OPTION_COVERAGE in row['coverage']:
            if row['target'] != TACIT[0] or set(row['settings']) != set(axes):
                raise ValueError(f'Unknown original option array row: {key}')
            recipes[row['platform']].add(settings_key(row['settings']))
            checks = [check for check in row['coverage'] if check != OPTION_COVERAGE]
            if not checks:
                continue
            row = {**row, 'coverage': checks}
        selected[key] = row

    assignments = defaultdict(set)
    actual = defaultdict(list)
    for platform_index, platform in enumerate(platforms):
        for option_key in sorted(recipes[platform]):
            opts = dict(option_key)
            memory = axes['memory'].index(opts['memory'])
            ila = axes['ila'].index(opts['ila'])
            tacit_target = TACIT[(memory + ila + platform_index) % len(TACIT)]
            # Keep positively exercised counters on the original SPI and
            # Tacit event recipes. BOOM covers independent RAM/clock/RTL paths.
            second = BOOM if not opts['counter'] and (memory + ila + platform_index) % 2 == 0 else SPI
            for target in (tacit_target, second):
                key = target, platform, option_key
                assignments[platform, option_key].add(target)
                if key in selected:
                    row = selected[key]
                    row['coverage'] = [*row['coverage'], OPTION_COVERAGE]
                else:
                    baseline = baselines[target, platform]
                    row = {
                        'phase': OPTION_COVERAGE, 'target': target, 'platform': platform,
                        'settings': opts, 'inventory': baseline['inventory'], 'coverage': [OPTION_COVERAGE],
                        'estimated_native_seconds': baseline['estimated_native_seconds'],
                        'estimated_total_seconds': baseline['estimated_total_seconds'],
                    }
                    if opts['counter']:
                        row['prerequisite'] = 'Verify activation of the original counter events and emitted mode.'
                        row['counter_activation_reference'] = OBSERVER_INVENTORIES[target]
                    selected[key] = row
                actual[target, platform].append(row)

    verify_option_coverage(assignments, recipes, axes, platforms)

    # Check both active counter modes on each input that has an observer recipe.
    # Promote existing option cases to the pilot without adding more compiles.
    pilots = {(r['target'], r['platform'], r['settings']['counter'])
              for r in selected.values() if r['phase'] == 'pilot'}
    for target, platform in product(TARGETS, platforms):
        modes = [defaults['counter']] if target == BOOM else axes['counter'][1:]
        for mode in modes:
            if (target, platform, mode) in pilots:
                continue
            eligible = [row for row in actual[target, platform]
                        if row['settings'] != defaults and row['settings']['counter'] == mode
                        and 'prior_disposition' not in row]
            chosen = max(eligible, key=lambda row: sum(
                value not in ('', 'normal') for value in row['settings'].values()
            ))
            chosen['phase'] = 'pilot'
            chosen['coverage'] = [*chosen['coverage'], 'diverse_input_pilot']

    pending = [r for r in selected.values() if 'prior_disposition' not in r]
    credited = [r for r in selected.values() if 'prior_disposition' in r]
    total_hours = sum(r['estimated_total_seconds'] for r in pending) / 3600
    budget_hours = summary['wall_hours'] - summary['reserve_hours']
    if total_hours > budget_hours:
        raise ValueError(f'Predicted {total_hours:.1f} hours exceeds the {budget_hours}-hour admission budget')
    phase_order = {phase: i for i, phase in enumerate(summary['pending_by_phase'])}
    pending.sort(key=lambda row: (phase_order.get(row['phase'], len(phase_order)), row_key(row)))
    result = {
        'parent_pending': summary['pending'],
        'pending': len(pending),
        'credited': len(credited),
        'option_recipe_count': len(assignments),
        'option_test_counts': {target: sum(len(actual[target, p]) for p in platforms) for target in TARGETS},
        'pending_by_phase': dict(Counter(row['phase'] for row in pending)),
        'estimated_serial_hours': round(total_hours, 1),
        'wall_hours': summary['wall_hours'],
        'reserve_hours': summary['reserve_hours'],
        'coverage': (
            'Each option recipe runs on two original designs through distinct input recipes. '
            'Pair coverage on all ten platforms survives removal of any one design or either source family. '
            'The pilot checks actual option activation. Active NIC mode stays in separate bridge tests.'
        ),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, records in (('pending', pending), ('credited', credited)):
        with (args.output / (filename + '.jsonl')).open('w') as stream:
            for row in records:
                stream.write(json.dumps(row, separators=(',', ':')) + '\n')
    (args.output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())

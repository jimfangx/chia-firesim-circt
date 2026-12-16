#!/usr/bin/env python3
"""Replace generic design baselines with compiler-interface representatives."""

import argparse
from collections import Counter, defaultdict
import itertools
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def row_key(row):
    return row['target'], row['platform'], tuple(sorted(row['settings'].items()))


def main(args):
    inventory = load(args.inventory)
    axes = inventory['axes']
    platforms = list(inventory['platforms'])
    targets = {record['name'] for record in inventory['targets'] if record['eligibility'] != 'excluded'}
    default = {axis: levels[0] for axis, levels in axes.items()}
    evidence = load(args.signatures)
    observations, unresolved = evidence['observations'], evidence['unresolved']
    if set(observations) & set(unresolved) or set(observations) | set(unresolved) != targets:
        raise ValueError('Input classification does not match the inventory')
    original = jsonl(args.parent / 'pending.jsonl') + jsonl(args.parent / 'credited.jsonl')
    parent_summary = load(args.parent / 'summary.json')
    panel = set(parent_summary['platform_panel_targets'])
    priority = {name: index for index, name in enumerate(parent_summary['pending_by_phase'])}
    by_signature = defaultdict(list)
    for target, observation in observations.items():
        by_signature[observation['signature']].append(target)
    fixed, matching = {}, defaultdict(list)
    for row in original:
        key = row_key(row)
        if row['target'] not in targets or row['settings'] != default:
            fixed[key] = row
            continue
        name, platform = key[:2]
        checks = set(row['coverage'])
        prior = row.get('prior_disposition', {}).get('classification')
        reset_control = name == 'chipyard.AsyncResetRocketConfig' and platform in {'f2', 'vitis'}
        if reset_control and prior == 'historical_native_baseline':
            # This extends MulticlockRocketConfig with async reset domains.
            # Keep an explicit regression even if the host endpoints match.
            row = {label: value for label, value in row.items() if label != 'prior_disposition'}
            row['phase'] = 'targeted_interactions'
            row['coverage'] = [*row['coverage'], 'async_reset_and_clock_crossing']
        if (
            checks.intersection({'pilot', 'targeted_interactions', 'platform_option_pairs'})
            or prior in {'passed_native_SDK_resources_full_RTL', 'source_platform_capacity_incompatible'}
            or (name in unresolved and name in panel)
            or reset_control
        ):
            fixed[key] = row
        if name in observations:
            matching[observations[name]['signature'], platform].append(row)

    def accepts_history(row):
        prior = row.get('prior_disposition', {})
        if prior.get('classification') != 'historical_native_baseline':
            return False
        source = observations[row['target']]['products']
        products = prior.get('input_sha256', {})
        return all(source[name] == products.get(name) for name in ('FireSim.fir', 'FireSim.anno.json'))

    selected = dict(fixed)
    coverage = []
    clusters = []
    current_target_budget = parent_summary['admission_budget_hours'] * 3600
    load_seconds = sum(r['estimated_total_seconds'] for r in fixed.values() if 'prior_disposition' not in r)
    for signature, members in sorted(by_signature.items(), key=lambda item: (-len(item[1]), sorted(item[1]))):
        head = min(members, key=lambda name: (name not in panel, name))
        clusters.append({'signature': signature, 'representative': head, 'designs': sorted(members)})
        available = [row for platform in platforms for row in matching[signature, platform]]
        already_represented = any(
            row_key(row) in fixed or accepts_history(row) or row['target'] in panel
            for row in available
        )
        fresh = None
        if not already_represented:
            fresh = min(
                available, default=None,
                key=lambda row: (
                    row['platform'] not in {'f2', 'vitis'}, 'prior_disposition' in row,
                    row['estimated_total_seconds'], row['target'],
                ),
            )
        for platform in platforms:
            candidates = matching[signature, platform]
            already = [row for row in candidates if row_key(row) in fixed]
            historical = [row for row in candidates if accepts_history(row)]
            # Baseline evidence has a real platform. A member's pass on
            # another platform cannot fill the slot.
            panel_rows = [row for row in candidates if row['target'] in panel]
            if already:
                chosen = min(already, key=lambda row: row['target'] != head)
            elif historical and not panel_rows:
                chosen = min(historical, key=lambda row: row['target'] != head)
            elif panel_rows or (fresh is not None and fresh['platform'] == platform):
                chosen = min(
                    panel_rows or [fresh],
                    key=lambda row: (
                        row['target'] not in panel,
                        row['target'] != head,
                        row['estimated_total_seconds'],
                        row['target'],
                    ),
                )
                if not accepts_history(chosen):
                    chosen = {key: value for key, value in chosen.items() if key != 'prior_disposition'}
                    if load_seconds + chosen['estimated_total_seconds'] > current_target_budget:
                        coverage.append({'signature': signature, 'platform': platform, 'state': 'deferred_by_budget'})
                        continue
                    load_seconds += chosen['estimated_total_seconds']
            else:
                state = 'outside_fresh_platform_panel' if candidates else 'no_candidate'
                coverage.append({'signature': signature, 'platform': platform, 'state': state})
                continue
            selected[row_key(chosen)] = chosen
            coverage.append({'signature': signature, 'platform': platform,
                             'state': chosen.get('prior_disposition', {}).get('classification', 'pending'),
                             'target': chosen['target']})

    # The known default case on each platform participates in the option array.
    for platform in platforms:
        representative_options = [row['settings'] for row in selected.values()
                                  if row['platform'] == platform and row['target'] == 'chipyard.TacitRocketConfig']
        for a, b in itertools.combinations(axes, 2):
            if {(r[a], r[b]) for r in representative_options} != set(itertools.product(axes[a], axes[b])):
                raise ValueError(f'Missing option-pair coverage on {platform}: {a}, {b}')

    scheduled = sorted((r for r in selected.values() if 'prior_disposition' not in r),
                       key=lambda r: (priority.get(r['phase'], len(priority)), -r['estimated_total_seconds'], row_key(r)))
    credited = [r for r in selected.values() if 'prior_disposition' in r]
    old_keys = {row_key(row) for row in original if 'prior_disposition' not in row}
    new_keys = {row_key(row) for row in scheduled}
    old_by_key = {row_key(row): row for row in original}
    recovered = {item['signature'] for item in coverage if 'target' in item}
    if recovered != set(by_signature):
        raise ValueError('A distinct observed signature has no representative on any platform')
    summary = {
        'parent_pending': parent_summary['pending'], 'pending': len(scheduled),
        'credited': len(credited), 'removed_from_original_pending': len(old_keys - new_keys),
        'promoted_to_fresh_representative': len(new_keys - old_keys),
        'distinct_observed_compiler_contracts': len(clusters),
        'classified_designs': len(observations), 'unclassified_designs': len(unresolved),
        'designs_with_matching_contract_peer': sum(len(group) - 1 for group in by_signature.values()),
        'designs_with_pending_cases': len({row['target'] for row in scheduled if row['target'] in targets}),
        'pending_by_phase': dict(Counter(row['phase'] for row in scheduled)),
        'contract_platform_dispositions': dict(Counter(item['state'] for item in coverage)),
        'estimated_serial_hours': round(sum(row['estimated_total_seconds'] for row in scheduled) / 3600, 1),
        'wall_hours': parent_summary['wall_hours'], 'reserve_hours': parent_summary['reserve_hours'],
        'scope': (
            'Groups are based on compiler-facing interfaces in the recorded elaborations. '
            'A distinct contract without matching history gets one fresh representative, preferring F2 or Vitis. '
            'The regression panel, option pairs and selected interactions cover all platforms. '
            'Validate the same contract when producing fresh inputs. Unknown designs are reported '
            'for frontend classification, with fresh compiles only for distinct contracts or targeted checks. '
            'A representative does not qualify application behavior of other group members.'
        ),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for row in scheduled:
        if row['target'] in observations and row['settings'] == default:
            row['expected_frontend_contract'] = observations[row['target']]['signature']
    for name, rows in (('pending', scheduled), ('credited', credited),
                       ('removed-pending', [old_by_key[key] for key in sorted(old_keys - new_keys)])):
        with (args.output / (name + '.jsonl')).open('w') as stream:
            for row in rows:
                stream.write(json.dumps(row, separators=(',', ':')) + '\n')
    for name, data in (('summary', summary), ('design-groups', clusters), ('unclassified', unresolved),
                       ('contract-platform-coverage', coverage)):
        (args.output / (name + '.json')).write_text(json.dumps(data, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--signatures', required=True, type=Path)
    parser.add_argument('--parent', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    main(parser.parse_args())

#!/usr/bin/env python3
"""Build the priority queue for a one-week FireSim qualification pass."""

import argparse
from collections import Counter, defaultdict
import itertools
import json
from pathlib import Path
from statistics import median

from core_matrix import AXES, COSPIKE_AUDIT, LEVEL_COUNTS, core_cases, native_receipts, read

PANEL = tuple('chipyard.' + name for name in (
    'RocketConfig', 'SmallBoomV4Config', 'TacitRocketConfig', 'TacitShuttleConfig',
    'SmallSPIFlashRocketConfig', 'MultiTSI4RocketConfig', 'GCDHLSRocketConfig',
    'GPIORocketConfig', 'UARTTSIRocketConfig', 'QuadChannelRocketConfig',
    'LLCChipletConfig', 'V4096Ara2LaneShuttleConfig', 'RadianceClusterConfig',
)) + ('firechip.chip.FireSimLargeBoomCospikeConfig', 'firechip.chip.FireSimCIRCTNICRocketConfig')
TACIT = 'chipyard.TacitRocketConfig'
COSPIKE = 'firechip.chip.FireSimLargeBoomCospikeConfig'
DEFAULT = (0,) * len(AXES)
SUPPLEMENTAL = {
    'library-control-width-inventory-20261122': (
        'freechips.rocketchip.system.DefaultSmallConfig', 'freechips.rocketchip.system.EightChannelConfig',
        'freechips.rocketchip.system.RoccExampleConfig',
    ),
    'constellation-inventory-v2-20261122': (
        'constellation.test.AXI4TestConfig00', 'constellation.test.TLTestConfigCrossbarCL',
        'constellation.test.TestConfig31', 'constellation.test.TestConfig61',
    ),
    'unit-observer-inventory-20261122': (
        'freechips.rocketchip.unittest.ECCUnitTestConfig',
        'freechips.rocketchip.unittest.TLXbarUnitTestConfig',
        'radiance.unittest.TensorUnitTestConfig',
    ),
}


def historical_seconds(results):
    samples = {}
    failures = {}
    for receipt in native_receipts(results):
        try:
            row = read(receipt)[0]
            if any(v not in ('', 'normal') for v in row['settings'].values()):
                continue
            key = row['target'], row['platform']
            timestamp = receipt.stat().st_mtime_ns
            if row.get('returncode') == 0 and row.get('status') == 'compiled':
                if timestamp > samples.get(key, (0, 0))[0]:
                    samples[key] = timestamp, float(row['seconds'])
            elif row.get('status') in ('elaboration_failed', 'adaptation_failed', 'compile_failed'):
                failures[key] = max(timestamp, failures.get(key, 0))
        except (FileNotFoundError, KeyError, json.JSONDecodeError):
            continue
    regressed = {key for key, (timestamp, _) in samples.items() if failures.get(key, 0) > timestamp}
    return {key: elapsed for key, (_, elapsed) in samples.items()}, regressed


def historical_baselines(path, results, inventory, targets):
    if path is None:
        return {}
    history = {}
    defaults = {axis: inventory['axes'][axis][0] for axis in AXES}
    with path.open() as stream:
        for row in map(json.loads, stream):
            key = row['target'], row['platform']
            prior = row.get('prior_pass')
            if key[0] not in targets or key[1] not in inventory['platforms'] or row['settings'] != defaults or not prior:
                continue
            receipt, digest = read(results / prior['receipt'])
            if digest != prior['receipt_sha256']:
                raise ValueError(f'Historical receipt changed: {prior["receipt"]}')
            if receipt.get('status') == 'compiled' and receipt.get('returncode') == 0:
                history[key] = prior
    return history


def main(args):
    inventory, inventory_hash = read(args.inventory)
    targets = [x['name'] for x in inventory['targets'] if x['eligibility'] != 'excluded']
    platforms = list(inventory['platforms'])
    if tuple(len(inventory['axes'][axis]) for axis in AXES) != LEVEL_COUNTS:
        raise ValueError('Unexpected option axes')
    if set(PANEL) - set(targets) or len(platforms) != 10:
        raise ValueError('Expected the reviewed platform and target inventory')
    if args.days <= 2:
        raise ValueError('Allow at least two days of contingency')
    history = historical_baselines(args.prior_core, args.results, inventory, set(targets))
    timings, regressed = historical_seconds(args.results)
    history = {key: receipt for key, receipt in history.items() if key not in regressed}
    by_target = defaultdict(list)
    for (target, _), elapsed in timings.items():
        by_target[target].append(elapsed)

    def estimate(target, platform):
        if '64MegaBoom' in target:
            return max(4 * 3600, timings.get((target, platform), 0))
        if target in by_target:
            return timings.get((target, platform), median(by_target[target]))
        return 4 * 60

    def scheduled_seconds(target, platform):
        native = round(estimate(target, platform))
        if '64MegaBoom' in target:
            # The retained original F2 receipt measured nearly four hours
            # native and eight hours in the full RTL consumer.
            return max(12 * 3600, native * 3)
        return round(native * (2 if native > 45 * 60 else 1.5))

    rows = {}

    def add(target, platform, options=DEFAULT, *, phase, extra=(), source=args.inventory):
        row_inventory = inventory if source == args.inventory else read(source)[0]
        names = {x['name'] for x in row_inventory['targets'] if x['eligibility'] != 'excluded'}
        if target not in names or platform not in row_inventory['platforms']:
            raise ValueError(f'Unlisted {target} or {platform} in {source}')
        settings = {axis: row_inventory['axes'][axis][i] for axis, i in zip(AXES, options)}
        for axis, values in row_inventory['axes'].items():
            settings.setdefault(axis, values[0])
        settings.update(extra)
        key = target, platform, tuple(sorted(settings.items()))
        if key in rows:
            if phase not in rows[key]['coverage']:
                rows[key]['coverage'].append(phase)
            return
        rows[key] = {
            'phase': phase, 'target': target, 'platform': platform, 'settings': settings,
            'inventory': str(source), 'coverage': [phase],
            'estimated_native_seconds': round(estimate(target, platform)),
            'estimated_total_seconds': scheduled_seconds(target, platform),
        }
        if target in (TACIT, COSPIKE) and settings['counter']:
            rows[key]['prerequisite'] = 'Select reachable original cover events and check that the counter activates.'

    def option(**changes):
        return tuple(inventory['axes'][axis].index(changes[axis]) if axis in changes else 0 for axis in AXES)

    other_platforms = [p for p in platforms if p != 'f2']
    # Two cases on each platform to measure throughput and verify feature activation.
    for platform in platforms:
        add(TACIT, platform, phase='pilot')
        add(TACIT, platform, option(memory='FRFCFS16GBQuadRankLLC4MB', counter='WithAutoCounter',
                                   asserts='WithSynthAsserts'), phase='pilot')
    # Start the longest reference cases early, with an exclusive worker.
    for target in sorted(targets, key=lambda name: -estimate(name, 'f2')):
        add(target, 'f2', phase='reference_baseline')
    for target in PANEL:
        for platform in platforms:
            add(target, platform, phase='platform_panel')
    high_cost = []
    for index, target in enumerate(targets):
        alt = other_platforms[index % len(other_platforms)]
        if max(estimate(target, 'f2'), estimate(target, alt)) > 45 * 60 and target not in PANEL:
            high_cost.append(target)
        else:
            add(target, alt, phase='rotating_baseline')

    for platform in ('f2', 'vitis'):
        for counter, asserts in itertools.product(inventory['axes']['counter'], inventory['axes']['asserts']):
            add(COSPIKE, platform, option(counter=counter, asserts=asserts), phase='targeted_interactions')
        for target in ('chipyard.RadianceFP16ClusterConfig', 'chipyard.V4096Ara2LaneShuttleConfig'):
            add(target, platform, option(ram='WithMultiCycleRamModels',
                                        threading='WithModelMultiThreading'), phase='targeted_interactions')
    # Exercise the actual two-way bridge, including the reviewed Vitis rejection.
    for platform, target in itertools.product(platforms, (
        'firechip.chip.FireSimCIRCTNICRocketConfig', 'firechip.chip.FireSimCIRCTTwoNICRocketConfig',
    )):
        for nic_mode in inventory['axes']['nic_mode']:
            add(target, platform, option(nic_mode=nic_mode), phase='targeted_interactions')
    for platform, memory in itertools.product(('f2', 'corigin'), (
        'FCFS16GBQuadRankLLC4MB', 'FRFCFS16GBQuadRankBankedLLC4MB',
    )):
        add('chipyard.QuadChannelRocketConfig', platform, option(memory=memory), phase='targeted_interactions')
    for platform, value in itertools.product(('f2', 'u250'), ('idbits=4,flight=8', 'idbits=0,flight=2')):
        add('chipyard.QuadChannelRocketConfig', platform, phase='targeted_interactions',
            extra=(('host_id_reuse', value),))
    add(COSPIKE, 'vitis', option(counter='WithAutoCounter'), phase='targeted_interactions',
        extra=(('control_address_bits', 'ctrlbits=16'),))
    for name, names in SUPPLEMENTAL.items():
        source = args.results / name / 'inventory.json'
        for target, platform in itertools.product(names, ('f2', 'vitis')):
            add(target, platform, phase='library_and_unit', source=source)

    # The six lanes are the same 90-row array used by the larger reduced core.
    labels = list('012345')
    array = {options for _, _, options in core_cases(labels, ['reference'])}
    for left, right in itertools.combinations(range(len(AXES)), 2):
        covered = {(r[left], r[right]) for r in array}
        if len(covered) != LEVEL_COUNTS[left] * LEVEL_COUNTS[right]:
            raise ValueError('Incomplete option-pair coverage')
    for platform, options in itertools.product(platforms, sorted(array)):
        add(TACIT, platform, options, phase='platform_option_pairs')

    prior, audit_hash = read(args.results / COSPIKE_AUDIT)
    known = {}
    if prior['compiler_sha256'] == args.compiler_sha256 and prior['status'].startswith('passed_independent_'):
        for entry in prior['rows']:
            _, receipt_hash = read(Path(entry['native_receipt']))
            if receipt_hash != entry['native_receipt_sha256']:
                raise ValueError(f'Invalid prior Cospike receipt on {entry["platform"]}')
            known[entry['platform']] = entry
    for row in rows.values():
        if row['target'] != COSPIKE or row['settings'] != {axis: inventory['axes'][axis][0] for axis in AXES}:
            continue
        if evidence := known.get(row['platform']):
            row['prior_disposition'] = dict(evidence, audit_sha256=audit_hash)

    def reuse_baseline(row):
        key = row['target'], row['platform']
        if (
            'prior_disposition' not in row
            and row['target'] not in PANEL
            and row['settings'] == {axis: inventory['axes'][axis][0] for axis in AXES}
            and key in history
        ):
            row['prior_disposition'] = dict(history[key], classification='historical_native_baseline')

    for row in rows.values():
        reuse_baseline(row)

    def baseline_row(target, platform):
        return rows.get((target, platform, tuple(sorted(
            (axis, inventory['axes'][axis][0]) for axis in AXES
        ))))

    budget_hours = 24 * (args.days - 2)
    projected_seconds = sum(row['estimated_total_seconds'] for row in rows.values()
                            if 'prior_disposition' not in row)
    if history:
        # Include the older passes in breadth accounting and spend new runs on
        # platform gaps. Keep secondary builds of the largest designs optional.
        for target, platform in sorted(history):
            if not baseline_row(target, platform):
                add(target, platform, phase='historical_baseline')
                reuse_baseline(baseline_row(target, platform))
        gaps = sorted(
            ((target, platform) for target, platform in itertools.product(targets, platforms)
             if not baseline_row(target, platform)),
            key=lambda pair: (estimate(*pair), pair),
        )
        for target, platform in gaps:
            cost = scheduled_seconds(target, platform)
            if target in high_cost or projected_seconds + cost > budget_hours * 3600:
                continue
            add(target, platform, phase='uncovered_platform_baseline')
            projected_seconds += cost

    pending = [row for row in rows.values() if 'prior_disposition' not in row]
    omitted_baselines = [
        {'target': target, 'platform': platform} for target, platform in itertools.product(targets, platforms)
        if not baseline_row(target, platform)
    ]
    native_hours = sum(row['estimated_native_seconds'] for row in pending) / 3600
    total_hours = sum(row['estimated_total_seconds'] for row in pending) / 3600
    summary = {
        'case_count': len(rows), 'pending': len(pending), 'qualified_current': sum(
            e['classification'] == 'passed_native_SDK_resources_full_RTL' for e in known.values()),
        'known_capacity_rejections': sum(
            e['classification'] == 'source_platform_capacity_incompatible' for e in known.values()),
        'pending_by_phase': dict(Counter(row['phase'] for row in pending)),
        'reference_baseline_targets': len(targets), 'platform_count': len(platforms),
        'platform_panel_targets': list(PANEL), 'option_array_rows_per_platform': len(array),
        'expensive_targets_without_additional_fresh_baselines': high_cost,
        'historical_baseline_credits': sum(
            row.get('prior_disposition', {}).get('classification') == 'historical_native_baseline'
            for row in rows.values()
        ),
        'historical_F2_baseline_credits': sum(
            row['platform'] == 'f2' and row.get('prior_disposition', {}).get('classification') == 'historical_native_baseline'
            for row in rows.values()
        ),
        'fresh_F2_baselines': sum(row['platform'] == 'f2' and row['target'] in targets and
                                 baseline_row(row['target'], 'f2') is row for row in pending),
        'baseline_pairs_in_scope': len(targets) * len(platforms) - len(omitted_baselines),
        'baseline_pairs_deferred': len(omitted_baselines),
        'estimated_serial_native_hours': round(native_hours, 1),
        'estimated_serial_hours_with_downstream_allowance': round(total_hours, 1),
        'wall_hours': args.days * 24, 'admission_budget_hours': budget_hours, 'reserve_hours': 48,
        'worker_model': 'Serial timing projection; parallel workers are optional after measuring peak memory.',
        'inventory_sha256': inventory_hash, 'compiler_sha256': args.compiler_sha256,
        'limitations': (
            'The schedule is a preflight estimate. The pilot must verify option activation and '
            'measure elapsed times. Use actual remaining wall time before admitting a case. '
            'Historical native baselines count toward breadth under their recorded compiler versions. '
            'The platform panel uses the requested compiler. Source incompatibility remains an outcome; '
            'option pairs that fail or do not activate must be reported as gaps or retried on '
            'another eligible representative. Additional target/platform and higher-order interactions are deferred.'
        ),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / 'pending.jsonl').open('w') as stream:
        for row in pending:
            stream.write(json.dumps(row, separators=(',', ':')) + '\n')
    with (args.output / 'credited.jsonl').open('w') as stream:
        for row in rows.values():
            if 'prior_disposition' in row:
                stream.write(json.dumps(row, separators=(',', ':')) + '\n')
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (args.output / 'deferred-baselines.json').write_text(json.dumps(omitted_baselines, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--results', required=True, type=Path)
    parser.add_argument('--compiler-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--prior-core', type=Path, help='Core JSONL with prior native passes for baseline breadth')
    main(parser.parse_args())

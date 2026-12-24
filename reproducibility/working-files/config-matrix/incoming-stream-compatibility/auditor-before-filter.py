#!/usr/bin/env python3
"""Read-only, source-pinned platform compatibility overlay for matrix receipts.

This recognizes the original Vitis incoming-stream limitation for the exact
SimpleNIC implementation. It never excludes a target globally, changes a
receipt, or counts a source rejection as a compiler pass. Unknown cases remain
coverage gaps. A separate original-Scala reference exercises the actual
FPGATop and SimpleNIC constructors; no bridge or engine logic is substituted.
"""
import argparse
from collections import Counter, deque
import json
from pathlib import Path
import re

import matrix

REVIEWED_SOURCES = {
    'sims/firesim/sim/midas/src/main/scala/midas/Config.scala':
        '165b62cfd5abd5fbe2b1c7e6f1d3c87032d739a3d85f25abdfdb8b36f99c8595',
    'sims/firesim/sim/midas/src/main/scala/configs/CompilerConfigs.scala':
        'f3921d4edb702ec5036b4491a27e99a8faee53c3ea81c43f51c59d519b383098',
    'sims/firesim/sim/midas/src/main/scala/midas/core/FPGATop.scala':
        'd21221aee9b2b442b4a109b513151c1044ebdb780503ce17a26d3f51cb71da71',
    'sims/firesim/sim/midas/src/main/scala/midas/core/FPGAManagedStreamEngine.scala':
        'e30df8d6cba25f348fed87a3c1a26b66656ba06df7cb3f6cfb6b5465f70ae561',
    'sims/firesim/sim/midas/src/main/scala/midas/widgets/UsesBridgeStreams.scala':
        '8a127cb4c3b90f5523e803eaedfd50575dd0a121f1bf59dc90c4b06353e204c2',
    'generators/firechip/goldengateimplementations/src/main/scala/SimpleNICBridge.scala':
        'caefcd14a8d78d4ad537dc4ce5e14e1502f045a06425c2c11655edf343736519',
}
NIC = 'firechip.goldengateimplementations.SimpleNICBridgeModule'
REASON = ('The original BaseVitisConfig selects FPGAManagedStreamEngine, which '
          'requires an empty incoming stream list. The reachable original '
          'SimpleNICBridgeModule unconditionally implements StreamFromHostCPU, '
          'including compile-time loopback. This is a platform-specific source '
          'rejection; the target remains eligible on other platforms.')


def reviewed_sources(root):
    for source, expected in REVIEWED_SOURCES.items():
        if matrix.digest(root / source) != expected:
            raise ValueError('Reviewed platform compatibility source changed: ' + source)


def incoming_nic_bridges(fir, annotations):
    circuit = re.search(r'^circuit\s+(\w+)\s*:', fir, re.M)
    if not circuit:
        raise ValueError('Missing FIRRTL circuit')
    circuit = circuit[1]
    modules = {}
    current = None
    for line in fir.splitlines():
        if match := re.match(r'^  (module|extmodule)\s+(\w+)\s*:', line):
            if match[2] in modules:
                raise ValueError('Duplicate FIRRTL module: ' + match[2])
            current = modules[match[2]] = {'instances': [], 'external': match[1] == 'extmodule'}
        elif current is not None and (match := re.match(r'^\s+inst\s+(\w+)\s+of\s+(\w+)(?:\s|$)', line)):
            current['instances'].append((match[1], match[2]))
    if circuit not in modules or modules[circuit]['external']:
        raise ValueError('Missing internal circuit root')
    paths = {circuit: []}
    queue = deque([circuit])
    while queue:
        parent = queue.popleft()
        for instance, child in modules[parent]['instances']:
            if child not in modules:
                raise ValueError('Unresolved FIRRTL instance: ' + child)
            if child not in paths:
                paths[child] = paths[parent] + [{'parent': parent, 'instance': instance, 'module': child}]
                queue.append(child)
    found = []
    seen = set()
    for row in annotations:
        if row.get('class') != 'firesim.lib.bridgeutils.BridgeAnnotation' or row.get('widgetClass') != NIC:
            continue
        # This catalog recognizes exactly the constructor-free original widget.
        if row.get('widgetConstructorKey') is not None:
            continue
        target = row.get('target', '')
        match = re.fullmatch(r'~' + re.escape(circuit) + r'\|(\w+)', target)
        if not match or match[1] not in paths:
            continue
        if target in seen:
            raise ValueError('Ambiguous duplicate SimpleNIC annotation')
        seen.add(target)
        found.append({'target': target, 'widget_class': NIC, 'instance_path': paths[match[1]]})
    return found


def verified_input(directory, manifest):
    directory = directory.resolve()
    receipt = directory / 'result.json'
    row = json.loads(receipt.read_text())
    target = next((t for t in manifest['targets'] if t['name'] == row.get('target')), None)
    if row.get('status') != 'elaborated' or not target:
        return None
    if (directory.name != matrix.input_identity(manifest, target)
            or row.get('input_schema') != matrix.INPUT_SCHEMA or row.get('configs') != target['configs']):
        return None
    command = row.get('command', [])
    if '-cp' not in command or command[command.index('-cp') + 1] != manifest['frontend']:
        raise ValueError('Frontend command mismatch: ' + str(receipt))
    products = row.get('products', {})
    if not {'FireSim.fir', 'FireSim.anno.json', 'FireSim.frontend.anno.json'} <= products.keys():
        raise ValueError('Incomplete elaboration products: ' + str(receipt))
    for name, digest in products.items():
        if matrix.digest(directory / name) != digest:
            raise ValueError('Elaboration product changed: ' + name)
    fir = (directory / 'FireSim.fir').read_text()
    annotations = json.loads((directory / 'FireSim.anno.json').read_text())
    start = fir.index(':%[[') + 3
    embedded, end = json.JSONDecoder().raw_decode(fir[start:])
    if fir[start + end:start + end + 1] != ']' or embedded != annotations:
        raise ValueError('Embedded/sidecar annotation mismatch')
    return {'target': target['name'], 'products': products, 'receipt_sha256': matrix.digest(receipt),
            'incoming_nic_bridges': incoming_nic_bridges(fir, annotations)}


def classify_cell(row, manifest, evidence):
    if row.get('platform') != 'vitis' or not evidence or not evidence['incoming_nic_bridges']:
        return None
    settings = row.get('settings', {})
    if set(settings) != set(manifest['axes']) or any(v not in manifest['axes'][k] for k, v in settings.items()):
        raise ValueError('Unrecognized matrix option axes')
    profile = '_'.join([v for k, v in settings.items() if v and k != 'nic_mode'] + ['BaseVitisConfig'])
    command = row.get('command', [])
    if (row.get('target') != evidence['target'] or row.get('frontend_sha256') != manifest['frontend_sha256']
            or row.get('input_schema') != matrix.INPUT_SCHEMA or row.get('inputs') != evidence['products']
            or row.get('profile') != profile or '--platform-config' not in command
            or command[command.index('--platform-config') + 1] != profile):
        raise ValueError('Cell/source/profile provenance mismatch')
    return {'decision': 'source_platform_unsupported', 'reason': REASON,
            'inconsistent_native_acceptance': row.get('status') == 'compiled',
            'original_status': row['status'], 'target': row['target'], 'platform': row['platform'],
            'settings': settings, 'incoming_nic_bridges': evidence['incoming_nic_bridges']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--results', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Choose a new immutable compatibility report')
    manifest = json.loads(args.inventory.read_text())
    if matrix.digest(manifest['frontend']) != manifest['frontend_sha256']:
        raise ValueError('Inventoried frontend changed')
    reviewed_sources(matrix.ROOT)
    cache, records = {}, []
    for root in args.results:
        for receipt in sorted(root.glob('rows/*/result.json')):
            row = json.loads(receipt.read_text())
            if row.get('platform') != 'vitis' or row.get('status') not in ('compiled', 'compile_failed'):
                continue
            directory = row['input_dir']
            if directory not in cache:
                cache[directory] = verified_input(Path(directory), manifest)
            if result := classify_cell(row, manifest, cache[directory]):
                records.append(dict(result, receipt=str(receipt.resolve()), receipt_sha256=matrix.digest(receipt),
                                    input_dir=directory, input_receipt_sha256=cache[directory]['receipt_sha256']))
    report = {'schema': 1, 'inventory': str(args.inventory.resolve()), 'inventory_sha256': matrix.digest(args.inventory),
              'auditor_sha256': matrix.digest(__file__), 'reviewed_sources': REVIEWED_SOURCES,
              'scope': 'Read-only overlay for completed receipts; no target/global inventory exclusions and no compiler passes inferred.',
              'counts': dict(Counter(r['decision'] for r in records)), 'records': records,
              'full_matrix_complete': False}
    matrix.write_json(args.output, report)
    print(json.dumps({'counts': report['counts'], 'targets': sorted({r['target'] for r in records}),
                      'inconsistent_native_acceptances': sum(r['inconsistent_native_acceptance'] for r in records)}, indent=2))


if __name__ == '__main__':
    main()

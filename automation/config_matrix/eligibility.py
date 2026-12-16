#!/usr/bin/env python3
"""Audit FPGA eligibility from verified, reachable, source-pinned hardware.

This is deliberately separate from the matrix runner so an audit cannot change
an in-flight inventory. A compiler failure, target name, or uninstantiated
external declaration never establishes an exclusion. Unrecognized resources
remain candidates. This currently recognizes only the reviewed DebugROB DPI
implementation; it is not a general Verilog synthesis checker.
"""
import argparse
from collections import Counter, deque
import copy
import json
import math
from pathlib import Path
import re

import matrix


REVIEWED_SOURCES = {
    'generators/rocket-chip/src/main/scala/rocket/DebugROB.scala':
        'c8d4abd25c1e3ae96c8cdd0b35cca2e18ec459fc34c443d84cf342d369ffdf52',
    'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v':
        'f553f113efa47ade8ef39d8c5de4b1bb75e528eb461fc8ebc620c71471cb3705',
    'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc':
        'af83a1c553d053971cb7c5b1d4954533d93b77984293800341a03d47706baab1',
}
DEBUG_ROB_MODULES = {'DebugROBPushTrace', 'DebugROBPushWb', 'DebugROBPopTrace'}
REASON = ('Reachable DebugROB external hardware uses the reviewed nonsynthesizable '
          'C++/DPI trace/writeback queue; no synthesizable implementation is supplied. '
          'Disabling debugROB would change the original trace semantics.')


def reviewed_resources(root):
    for source, expected in REVIEWED_SOURCES.items():
        if matrix.digest(root / source) != expected:
            raise ValueError('Reviewed eligibility source changed: ' + source)
    return {Path(p).name: (root / p).read_text()
            for p in REVIEWED_SOURCES if p.endswith(('.v', '.cc'))}


def hardware_audit(fir, annotations, resources):
    """Return an exclusion only for reachable modules bound to exact resources.

    Instance paths distinguish real hardware from dead declarations. FIRRTL
    module names may be renamed/deduplicated; defname and annotation attachment
    determine their implementation. Keep a path per module, rather than
    expanding all cloned instances of a large design.
    """
    circuit = re.search(r'^circuit\s+(\w+)\s*:', fir, re.M)
    if not circuit:
        raise ValueError('Missing FIRRTL circuit')
    circuit = circuit[1]
    modules = {}
    current = None
    for line in fir.splitlines():
        m = re.match(r'^  (module|extmodule)\s+(\w+)\s*:', line)
        if m:
            if m[2] in modules:
                raise ValueError('Duplicate FIRRTL module: ' + m[2])
            current = modules[m[2]] = {'external': m[1] == 'extmodule', 'instances': []}
        elif current is not None:
            if m := re.match(r'^\s+inst\s+(\w+)\s+of\s+(\w+)(?:\s|$)', line):
                current['instances'].append((m[1], m[2]))
            elif m := re.match(r'^\s+defname\s*=\s*(\w+)\s*$', line):
                current['defname'] = m[1]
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
    inline = [a for a in annotations
              if a.get('class') == 'firrtl.transforms.BlackBoxInlineAnno']
    # A conflicting global output filename makes the implementation ambiguous.
    conflicts = sorted({a['name'] for a in inline if a.get('name') in resources
                        and a.get('text') != resources[a['name']]})
    matched, unresolved = [], []
    for name, path in paths.items():
        module = modules[name]
        if not module['external'] or module.get('defname') not in DEBUG_ROB_MODULES:
            continue
        bound = [a for a in inline if a.get('target') in
                 (circuit + '.' + name, '~' + circuit + '|' + name)]
        present = {a.get('name') for a in bound if a.get('name') in resources
                   and a.get('text') == resources[a['name']]}
        evidence = {'module': name, 'defname': module['defname'], 'instance_path': path}
        if not conflicts and present == set(resources):
            matched.append(evidence)
        else:
            unresolved.append(dict(evidence, missing_resources=sorted(set(resources) - present)))
    return {'decision': 'excluded' if matched else 'not_proven_ineligible',
            'reason': REASON if matched else 'No reviewed nonsynthesizable hardware established',
            'reachable_module_count': len(paths), 'matched_external_modules': matched,
            'unresolved_debugrob_modules': unresolved, 'conflicting_resource_names': conflicts}


def audit_input(directory, manifest, resources):
    """Verify provenance before consuming a cached elaboration as evidence."""
    directory = directory.resolve()
    receipt = directory / 'result.json'
    result = json.loads(receipt.read_text())
    target = next((t for t in manifest['targets'] if t['name'] == result.get('target')), None)
    if target is None or result.get('status') != 'elaborated':
        return None
    if (directory.name != matrix.input_identity(manifest, target) or
            result.get('input_schema') != matrix.INPUT_SCHEMA or
            result.get('configs') != target['configs']):
        return None  # Historical frontend/source/composition is not current evidence.
    command = result.get('command', [])
    if '-cp' not in command or command[command.index('-cp') + 1] != manifest['frontend']:
        raise ValueError('Elaboration frontend command mismatch: ' + str(receipt))
    products = result.get('products', {})
    required = {'FireSim.fir', 'FireSim.anno.json', 'FireSim.frontend.anno.json'}
    if not required <= products.keys():
        raise ValueError('Missing input products: ' + str(receipt))
    for product, expected in products.items():
        path = directory / product
        if not path.is_file() or matrix.digest(path) != expected:
            raise ValueError('Elaboration product changed: ' + str(path))
    fir = (directory / 'FireSim.fir').read_text()
    annotations = json.loads((directory / 'FireSim.anno.json').read_text())
    start = fir.index(':%[[') + 3
    embedded, end = json.JSONDecoder().raw_decode(fir[start:])
    if fir[start + end:start + end + 1] != ']' or embedded != annotations:
        raise ValueError('Embedded/sidecar annotation mismatch: ' + str(receipt))
    evidence = hardware_audit(fir, annotations, resources)
    evidence.update(target=target['name'], input_dir=str(directory), products=products,
                    receipt_sha256=matrix.digest(receipt))
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, action='append', required=True,
                        help='A matrix inputs directory (repeatable)')
    parser.add_argument('--output', type=Path, required=True,
                        help='New directory for immutable audit and derived inventory')
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Audit output already exists; choose a new snapshot directory')
    manifest = json.loads(args.inventory.read_text())
    if matrix.digest(manifest['frontend']) != manifest['frontend_sha256']:
        raise ValueError('Frontend assembly changed')
    if matrix.sources()[1] != manifest['sources']:
        raise ValueError('Inventoried sources changed')
    resources = reviewed_resources(matrix.ROOT)
    records = []
    for directory in args.inputs:
        for receipt in sorted(directory.glob('*/result.json')):
            if evidence := audit_input(receipt.parent, manifest, resources):
                records.append(evidence)
    decisions = {}
    for record in records:
        previous = decisions.setdefault(record['target'], record['decision'])
        if previous != record['decision']:
            raise ValueError('Inconsistent elaborations: ' + record['target'])
    excluded = sorted(t for t, d in decisions.items() if d == 'excluded')
    report = {'schema': 1, 'inventory': str(args.inventory.resolve()),
              'inventory_sha256': matrix.digest(args.inventory),
              'auditor_sha256': matrix.digest(__file__), 'reviewed_sources': REVIEWED_SOURCES,
              'excluded_targets': excluded, 'records': records,
              'scope': 'Source-pinned DebugROB DPI eligibility only; absence is not proof of synthesizability. '
                       'Compiler failures/timeouts and target names never imply exclusion.'}
    matrix.write_json(args.output / 'audit.json', report)
    derived = copy.deepcopy(manifest)
    for target in derived['targets']:
        if target['name'] in excluded:
            target.update(eligibility='excluded', reason=REASON,
                          eligibility_evidence={'audit': str((args.output / 'audit.json').resolve()),
                                                'sha256': matrix.digest(args.output / 'audit.json')})
    derived['parent_inventory'] = {'path': str(args.inventory.resolve()),
                                   'sha256': matrix.digest(args.inventory)}
    derived['eligibility_audit'] = {'path': str((args.output / 'audit.json').resolve()),
                                    'sha256': matrix.digest(args.output / 'audit.json')}
    count = sum(t['eligibility'] != 'excluded' for t in derived['targets'])
    derived['planned_rows'] = count * len(derived['platforms']) * math.prod(map(len, derived['axes'].values()))
    matrix.write_json(args.output / 'inventory.json', derived)
    print(json.dumps({'decisions': dict(Counter(decisions.values())), 'excluded_targets': excluded,
                      'remaining_candidates': count, 'planned_rows': derived['planned_rows']}))


if __name__ == '__main__':
    main()

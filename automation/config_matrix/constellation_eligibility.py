#!/usr/bin/env python3
"""Audit original evaluation targets for reachable, source-pinned DPI traffic.

Compiler failures and configuration names never establish an exclusion. This
recognizes only the reviewed TrafficEval implementation, attached by exact
inline resources to an external module reachable from the original harness.
"""
import argparse
from collections import deque
import copy
import json
import math
from pathlib import Path
import re

import matrix

REVIEWED = {
    'generators/constellation/src/main/scala/test/TrafficEvalHarness.scala':
        'f32091f125f9b71323e1c0da11e53a12ce14cb571a4d9096fd9479ce702d5102',
    'generators/constellation/src/main/resources/vsrc/TrafficEval.v':
        '83d5d19f7a5125bc7a95e218a8326122e9159b78fc4d142715ad67f04eab1e4b',
    'generators/constellation/src/main/resources/csrc/TrafficEval.cpp':
        '2ee05e9d4d5f265baa23deccfb45f104b2de3c7fef18843f9371f494c4d2d433',
    'generators/constellation/src/main/resources/csrc/TrafficEval.h':
        'fb24b6b2cb9dc8f375dc23b19bffed2cd890558e271c1e89f4941b01ecfa0239',
    'generators/constellation/src/main/resources/csrc/netrace/netrace.c':
        '3f331e08cb1b84ceeb538930a7c1eff2736ca347ad3cb27994e802cb4928d66a',
    'generators/constellation/src/main/resources/csrc/netrace/netrace.h':
        '7720288ea5c6c0a80dab3989bb844ae485f3db87e50e51871805397c1e6cc634',
}
REASON = ('Original evaluation traffic, handshake outputs, and success/fatal signals '
          'depend on the reviewed unconditional ingress_tick/egress_tick DPI-C '
          'implementation and C++ state. No synthesizable replacement is supplied; '
          'removing it would change the original workload and checks.')


def hardware_audit(fir, annotations, resources):
    circuit = re.search(r'^circuit\s+(\w+)\s*:', fir, re.M)
    if not circuit:
        raise ValueError('Missing circuit')
    circuit = circuit[1]
    modules, current = {}, None
    for line in fir.splitlines():
        if match := re.match(r'^  (module|extmodule)\s+(\w+)\s*:', line):
            assert match[2] not in modules
            current = modules[match[2]] = {'external': match[1] == 'extmodule', 'instances': []}
        elif current is not None:
            if match := re.match(r'^\s+inst\s+(\w+)\s+of\s+(\w+)(?:\s|$)', line):
                current['instances'].append((match[1], match[2]))
            elif match := re.match(r'^\s+defname\s*=\s*(\w+)\s*$', line):
                current['defname'] = match[1]
    if circuit not in modules or modules[circuit]['external']:
        raise ValueError('Missing internal root')
    paths, queue = {circuit: []}, deque([circuit])
    while queue:
        parent = queue.popleft()
        for instance, child in modules[parent]['instances']:
            if child not in modules:
                raise ValueError('Unresolved instance: ' + child)
            if child not in paths:
                paths[child] = paths[parent] + [{'parent': parent, 'instance': instance, 'module': child}]
                queue.append(child)
    inline = [a for a in annotations if a.get('class') == 'firrtl.transforms.BlackBoxInlineAnno']
    conflicts = sorted({a['name'] for a in inline if a.get('name') in resources and a.get('text') != resources[a['name']]})
    matched, unresolved = [], []
    for name, path in paths.items():
        module = modules[name]
        if not module['external'] or module.get('defname') not in {'TrafficEvalIngress', 'TrafficEvalEgress'}:
            continue
        bound = [a for a in inline if a.get('target') in (circuit + '.' + name, '~' + circuit + '|' + name)]
        present = {a['name'] for a in bound if a.get('name') in resources and a.get('text') == resources[a['name']]}
        evidence = {'module': name, 'defname': module['defname'], 'instance_path': path}
        if not conflicts and present == set(resources):
            matched.append(evidence)
        else:
            unresolved.append(dict(evidence, missing_resources=sorted(set(resources) - present)))
    return {'decision': 'excluded' if matched else 'not_proven_ineligible',
            'reason': REASON if matched else 'No reviewed reachable DPI traffic implementation established.',
            'reachable_module_count': len(paths), 'matched_external_modules': matched,
            'unresolved_external_modules': unresolved, 'conflicting_resource_names': conflicts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--elaborations', type=Path, required=True)
    parser.add_argument('--source-check', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Choose a new audit output directory')
    inputs = {str(p.resolve()): matrix.digest(p) for p in
              [args.inventory, args.elaborations, args.source_check, Path(__file__)]}
    manifest = json.loads(args.inventory.read_text())
    assert matrix.digest(manifest['frontend']) == manifest['frontend_sha256']
    for path, sha in REVIEWED.items():
        assert matrix.digest(matrix.ROOT / path) == sha, 'Reviewed implementation changed: ' + path
    resources = {Path(p).name: (matrix.ROOT / p).read_text() for p in REVIEWED if not p.endswith('.scala')}
    current = json.loads(args.source_check.read_text())
    assert current['returncode'] == 0 and current['inputs_unchanged']
    assert current['compiled_classes'] == current['byte_identical_classes'] > 0
    assert current['input_sha256'].get(manifest['frontend']) == manifest['frontend_sha256']
    assert all(matrix.digest(p) == h for p, h in current['input_sha256'].items())
    run = json.loads(args.elaborations.read_text())
    assert run['frontend_sha256'] == manifest['frontend_sha256']
    assert all(matrix.digest(p) == h for p, h in run['input_sha256'].items())
    records = []
    for step in run['elaborations']:
        target = next(t for t in manifest['targets'] if t['name'] == step['target'])
        assert target['family'] == 'eval'
        if step['returncode'] != 0:
            records.append({'target': target['name'], 'decision': 'not_proven_ineligible', 'reason': 'Original elaboration failed; failure does not prove ineligibility.'})
            continue
        command = step['command']
        assert command[command.index('-cp') + 1] == manifest['frontend']
        assert command[command.index('--configs') + 1].split(',') == target['configs']
        assert command[command.index('--top-module') + 1] == 'constellation.test.EvalHarness'
        directory = Path(command[command.index('--target-dir') + 1])
        assert all(matrix.digest(directory / n) == h for n, h in step['products'].items())
        fir = (directory / 'FireSim.fir').read_text()
        annotations = json.loads((directory / 'FireSim.anno.json').read_text())
        start = fir.index(':%[[') + 3
        embedded, end = json.JSONDecoder().raw_decode(fir[start:])
        assert fir[start + end:start + end + 1] == ']' and embedded == annotations
        evidence = hardware_audit(fir, annotations, resources)
        records.append(dict(evidence, target=target['name'], products=step['products'], input_dir=str(directory)))
    excluded = sorted({r['target'] for r in records if r['decision'] == 'excluded'})
    assert all(matrix.digest(p) == h for p, h in inputs.items()), 'Audit input changed; use an immutable elaboration receipt snapshot'
    report = {'status': 'audited', 'reviewed_sources': REVIEWED, 'records': records,
              'excluded_targets': excluded, 'all_original_elaborations_finished': run['all_invocations_finished'],
              'input_sha256': inputs,
              'scope': 'Reviewed reachable TrafficEval DPI implementation only. Unknown resources, failed elaborations, and pending targets remain gaps. Exclusions are not compilation passes.', 'full_matrix_complete': False}
    matrix.write_json(args.output / 'audit.json', report)
    derived = copy.deepcopy(manifest)
    for target in derived['targets']:
        if target['name'] in excluded:
            target.update(eligibility='excluded', reason=REASON,
                          eligibility_evidence={'path': str((args.output / 'audit.json').resolve()), 'sha256': matrix.digest(args.output / 'audit.json')})
    derived['parent_inventory'] = {'path': str(args.inventory.resolve()), 'sha256': matrix.digest(args.inventory)}
    derived['planned_rows'] = sum(t['eligibility'] != 'excluded' for t in derived['targets']) * len(derived['platforms']) * math.prod(map(len, derived['axes'].values()))
    matrix.write_json(args.output / 'inventory.json', derived)
    print(json.dumps({'audited_targets': len(records), 'source_proven_exclusions': len(excluded)}))


if __name__ == '__main__':
    main()

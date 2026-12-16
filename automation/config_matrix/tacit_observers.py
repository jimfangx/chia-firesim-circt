#!/usr/bin/env python3
"""Select existing reachable Tacit target cover events without RTL edits.

The original Chipyard cover annotations require explicit module selection.
Enabling AutoCounter alone does not activate them. This creates an immutable
child inventory and annotation-only cached elaborations for the real original
TLFIFOFixer cover events. Duplicate labels receive their original event reference
as a suffix: the SFC AutoCounter widget also requires distinct MMIO names. Every
event, expression, clock, reset and description is preserved.
"""
import argparse
import copy
from collections import Counter
import json
import math
from pathlib import Path
import re
import shutil

import matrix
from hardware_fidelity import collect, reachable

ROOT = Path(__file__).resolve().parents[2]
SELECTED_MODULE = 'TLFIFOFixer'
CLASS = 'midas.targetutils.AutoCounterCoverModuleFirrtlAnnotation'


def prepare(parent, baseline, output):
    parent, baseline, output = (Path(p).resolve() for p in (parent, baseline, output))
    output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads(parent.read_text())
    audit = json.loads((baseline / 'all20-verification.json').read_text())
    assert audit['status'] == 'passed_independent_all20_original_Tacit_baseline_cells_ten_platforms_native_SDK_resources_full_RTL_audit' and audit['verified_cells'] == 20
    assert matrix.digest(manifest['frontend']) == manifest['frontend_sha256']
    pins = {str(p): matrix.digest(p) for p in [Path(__file__).resolve(), parent,
                                               baseline / 'all20-verification.json']}
    derived = copy.deepcopy(manifest)
    relative = str(Path(__file__).resolve().relative_to(ROOT))
    derived['sources'][relative] = matrix.digest(__file__)
    derived['parent_inventory'] = {'path': str(parent), 'sha256': matrix.digest(parent)}
    derived['source_counter_selection'] = {
        'module': SELECTED_MODULE, 'annotation_class': CLASS,
        'duplicate_label_policy': 'Append the original event reference to every colliding label.',
        'scope': 'Original reachable target cover events only. Hardware unchanged; '
                 'counter and assertion activation require native product audits.'}
    derived['scope'] += ' Explicit selection of all original reachable TLFIFOFixer cover events; duplicate display labels disambiguated by original event reference; no hardware or event-expression edits.'
    derived['planned_rows'] = sum(t['eligibility'] != 'excluded' for t in derived['targets']) * len(
        derived['platforms']) * math.prod(len(v) for v in derived['axes'].values())
    targets = {r['target'] for r in audit['new_rows'] + audit['inherited_rows']}
    assert targets == {'chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig'}
    prepared = []
    for name in sorted(targets):
        rf = next(f for f in baseline.glob('*/rows/*/result.json')
                  if (lambda r: r['target'] == name and r['status'] == 'compiled')(json.loads(f.read_text())))
        row = json.loads(rf.read_text())
        assert row['status'] == 'compiled'
        source = Path(row['input_dir'])
        for n, h in row['inputs'].items():
            assert matrix.digest(source / n) == h
        pins[str(rf)] = matrix.digest(rf)
        original = (source / 'FireSim.fir').read_text()
        annotations = json.loads((source / 'FireSim.anno.json').read_text())
        circuit = re.search(r'^circuit (\w+)\s*:', original, re.M)[1]
        modules = reachable(collect(source / 'FireSim.fir'), 'DigitalTop')
        assert SELECTED_MODULE in modules
        selected = [a for a in annotations
                    if a.get('class') == 'midas.targetutils.AutoCounterFirrtlAnnotation'
                    and a['target'].startswith('~' + circuit + '|' + SELECTED_MODULE + '>')]
        assert selected and all(a.get('coverGenerated') for a in selected)
        selector = {'class': CLASS, 'target': '~' + circuit + '|' + SELECTED_MODULE}
        assert selector not in annotations
        updated = copy.deepcopy(annotations)
        label_counts = Counter(a['label'] for a in selected)
        label_changes = []
        selected_targets = {a['target'] for a in selected}
        for before, after in zip(annotations, updated):
            if before.get('target') in selected_targets and before.get('class') == 'midas.targetutils.AutoCounterFirrtlAnnotation':
                if label_counts[before['label']] > 1:
                    after['label'] = before['label'] + '__' + before['target'].split('>', 1)[1]
                    label_changes.append({'target': before['target'], 'before': before['label'],
                                          'after': after['label']})
                assert {k: v for k, v in before.items() if k != 'label'} == {
                    k: v for k, v in after.items() if k != 'label'}
            else:
                assert before == after
        selected_after = [a for a in updated if a.get('class') == 'midas.targetutils.AutoCounterFirrtlAnnotation'
                          and a.get('target') in selected_targets]
        assert len(selected_after) == len(selected)
        assert len({a['label'] for a in selected_after}) == len(selected_after)
        updated.append(selector)
        start = original.index(':%[[') + 3
        embedded, end = json.JSONDecoder().raw_decode(original[start:])
        assert embedded == annotations and original[start + end] == ']'
        changed = original[:start] + json.dumps(updated, separators=(',', ':')) + original[start + end:]
        body = re.search(r'^  (?:ext)?module ', original, re.M).start()
        newbody = re.search(r'^  (?:ext)?module ', changed, re.M).start()
        assert original[body:] == changed[newbody:], 'Annotation selection changed hardware'
        target = next(t for t in derived['targets'] if t['name'] == name)
        dest = output / 'inputs' / matrix.input_identity(derived, target)
        dest.parent.mkdir(exist_ok=True)
        shutil.copytree(source, dest)
        (dest / 'FireSim.fir').write_text(changed)
        matrix.write_json(dest / 'FireSim.anno.json', updated)
        receipt = json.loads((source / 'result.json').read_text())
        before_products = dict(receipt['products'])
        receipt['products'] = {n: matrix.digest(dest / n) for n in before_products}
        receipt['annotation_overlay'] = {
            'tool': str(Path(__file__).resolve()), 'tool_sha256': matrix.digest(__file__),
            'original_receipt': str(source / 'result.json'),
            'original_receipt_sha256': matrix.digest(source / 'result.json'),
            'original_products': before_products, 'added_annotation': selector,
            'all_module_bodies_byte_identical': True,
            'original_event_targets_expressions_clocks_resets_descriptions_retained': True,
            'duplicate_label_changes': label_changes}
        matrix.write_json(dest / 'result.json', receipt)
        prepared.append({'target': name, 'input_dir': str(dest), 'original_input_dir': str(source),
                         'original_module_body_sha256': __import__('hashlib').sha256(original[body:].encode()).hexdigest(),
                         'selected_original_event_count': len(selected),
                         'selected_original_event_annotations': selected,
                         'selected_event_annotations': selected_after,
                         'duplicate_label_changes': label_changes,
                         'overlay_receipt_sha256': matrix.digest(dest / 'result.json')})
    assert len(prepared) == 2
    assert all(matrix.digest(p) == h for p, h in pins.items())
    matrix.write_json(output / 'inventory.json', derived)
    matrix.write_json(output / 'observer-selection.json', {
        'status': 'passed_annotation_only_original_event_selection', 'input_sha256': pins,
        'inventory_sha256': matrix.digest(output / 'inventory.json'), 'targets': prepared,
        'scope': 'Original reachable cover module selection. Exact original module bodies '
                 'and all existing event targets, expressions, clocks, resets, descriptions retained. '
                 'Only duplicate labels gain their original event reference as suffix. Disabled hardware identity and '
                 'actual CSV/Printf/assertion activation remain native checks.',
        'full_matrix_complete': False})
    return derived


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.parent, args.baseline, args.output)

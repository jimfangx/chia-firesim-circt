#!/usr/bin/env python3
"""Audit unchanged original NoC hardware around explicit TrafficEval shims.

Normalize only exact adapter module names and BlackBox io flattening, plus
the Scala line number in the unchanged original fatal-assert diagnostic.
No queue, traffic parameter, expression, reset, clock or predicate is removed.
"""
import argparse
import difflib
import json
from pathlib import Path
import re

from debug_rob_fidelity import bodies
from hardware_fidelity import collect, reachable
from matrix import digest, write_json


def verify(original, adapted, output):
    original, adapted, output = (Path(p).resolve() for p in (original, adapted, output))
    output.mkdir(parents=True, exist_ok=False)
    files = [Path(__file__).resolve(), original, adapted,
             Path(__file__).with_name('debug_rob_fidelity.py').resolve(),
             Path(__file__).with_name('hardware_fidelity.py').resolve()]
    pins = {str(p): digest(p) for p in files}
    a, b = bodies(original), bodies(adapted)
    ra, rb = reachable(collect(original), 'EvalHarness'), reachable(collect(adapted), 'EvalHarness')
    kind = r'(?:Ingress|Egress)(?:_\d+)?'
    oldadapters = {n for n in ra if re.fullmatch('TrafficEval' + kind, n)}
    newadapters = {n for n in rb if re.fullmatch('SourceNoCEval' + kind, n)}
    assert oldadapters and newadapters and ra - oldadapters == rb - newadapters
    same, changed = 0, []
    for name in sorted(ra - oldadapters):
        old, new = a[name], b[name]
        if old == new:
            same += 1
            continue
        instances = re.findall(r'^([ \t]+)inst (\w+) of (TrafficEval' + kind + r')\b', old, re.M)
        replacements = re.findall(r'^([ \t]+)inst (\w+) of (SourceNoCEval' + kind + r')\b', new, re.M)
        assert len(instances) == len(replacements) > 0
        mappings = []
        for (indent, instance, module), (newindent, newinstance, newmodule) in zip(instances, replacements):
            assert indent == newindent and instance == newinstance
            assert newmodule == module.replace('TrafficEval', 'SourceNoCEval', 1)
            new = re.sub(r'(^' + re.escape(indent) + 'inst ' + re.escape(instance) + ' of )' +
                         re.escape(newmodule) + r'\b', lambda m: m[1] + module, new, flags=re.M)
            # Port tokens in operations change; original Scala diagnostics
            # still contain the literal text "egress.io.fatal".
            pieces = re.split(r'("(?:[^"\\]|\\.)*")', new)
            for i in range(0, len(pieces), 2):
                pieces[i] = re.sub(r'\b' + re.escape(instance) + r'\.io\b', instance, pieces[i])
            new = ''.join(pieces)
            mappings.append({'instance': instance, 'original_module': module, 'shim_module': newmodule})
        # The isolated Scala overlay moves source lines, but preserves both
        # the complete fatal predicate and all diagnostic text beyond its
        # numeric source location. Do not normalize arbitrary string literals.
        diagnostic = r'(?<=at TrafficEvalHarness\.scala:)\d+(?= assert\(!egress\.io\.fatal\))'
        oldlines, newlines = re.findall(diagnostic, old), re.findall(diagnostic, new)
        assert len(oldlines) == len(newlines)
        old_compare, new_compare = re.sub(diagnostic, 'SOURCE_LINE', old), re.sub(diagnostic, 'SOURCE_LINE', new)
        if old_compare != new_compare:
            (output / (name + '.diff')).write_text(''.join(difflib.unified_diff(
                old_compare.splitlines(True), new_compare.splitlines(True))))
            raise AssertionError('Original NoC operations differ: ' + name)
        changed.append({'module': name, 'adapter_references': mappings,
                        'fatal_diagnostic_source_lines': {'original': oldlines, 'adapted': newlines}})
    assert all(digest(p) == h for p, h in pins.items())
    record = {'status': 'passed', 'input_sha256': pins, 'identical_nonadapter_definitions': same,
              'adapter_reference_definitions': changed, 'original_DPI_definitions': sorted(oldadapters),
              'source_shim_definitions': sorted(newadapters),
              'scope': 'Complete reachable original EvalHarness hardware, including original NoC, '
                       'flow/pipe queues, success and fatal predicates. Only exact adapter references, '
                       'BlackBox io flattening and the source-line number in the unchanged fatal '
                       'diagnostic normalized. All remaining statements, constants, types, resets '
                       'and clocks identical. Adapter and source/native timing require separate proofs.',
              'full_matrix_complete': False}
    write_json(output / 'verification.json', record)
    print('Original NoCEval hardware fidelity:', same, 'identical definitions;', len(changed), 'reference changes')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--adapted', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    verify(args.original, args.adapted, args.output)

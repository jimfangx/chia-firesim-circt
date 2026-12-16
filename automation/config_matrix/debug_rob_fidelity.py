#!/usr/bin/env python3
"""Compare original DigitalTop hardware with a source-backed DebugROB adapter.

Only exact DebugROB instance names/types, BlackBox io flattening, and the
equivalent nine-field pop-result bulk connection are normalized. Instances
inside conditional blocks are included. This does not prove adapter timing.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re

from hardware_fidelity import LOCATION, collect, reachable


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bodies(path):
    text = LOCATION.sub('', Path(path).read_text())
    marks = list(re.finditer(r'^  (?:ext)?module (\w+)\b', text, re.M))
    return {m[1]: text[m.start():marks[i+1].start() if i+1 < len(marks) else len(text)]
            for i, m in enumerate(marks)}


def verify(original, adapted, output):
    original, adapted, output = map(lambda p: Path(p).resolve(), (original, adapted, output))
    output.mkdir(parents=True, exist_ok=False)
    pins = {str(p): digest(p) for p in [Path(__file__).resolve(), original, adapted,
            Path(__file__).with_name('hardware_fidelity.py').resolve()]}
    a, b = bodies(original), bodies(adapted)
    ra, rb = reachable(collect(original), 'DigitalTop'), reachable(collect(adapted), 'DigitalTop')
    kinds = r'DebugROB(?:PushTrace|PushWb|PopTrace)(?:_\d+)?'
    oldadapters = {n for n in ra if re.fullmatch(kinds, n)}
    newadapters = {n for n in rb if re.fullmatch('Source' + kinds, n)}
    assert oldadapters and newadapters
    assert ra - oldadapters == rb - newadapters, 'Reachable nonadapter definitions differ'
    changes, same = [], 0
    for name in sorted(ra - oldadapters):
        old, new = a[name], b[name]
        if old == new:
            same += 1
            continue
        oldinst = re.findall(r'^([ \t]+)inst (\w+) of (' + kinds + r')\b', old, re.M)
        newinst = re.findall(r'^([ \t]+)inst (\w+) of (Source' + kinds + r')\b', new, re.M)
        assert len(oldinst) == len(newinst) > 0, name
        mapping, temps, nested = {}, {}, []
        for (indent, oi, om), (newindent, ni, nm) in zip(oldinst, newinst):
            assert newindent == indent and nm == 'Source' + om, (name, om, nm)
            mapping[ni] = oi
            if len(indent) > 4:
                nested.append(oi)
            new = re.sub(r'(^' + re.escape(indent) + r'inst )' + re.escape(ni) +
                         r'( of )' + re.escape(nm) + r'\b',
                         lambda m: m[1] + oi + m[2] + om, new, flags=re.M)
            new = re.sub(r'\b' + re.escape(ni) + r'\.io\b', oi, new)
            if 'PopTrace' in om:
                fields = re.findall(r'^([ \t]+)connect (\w+)\.(\w+), ' +
                                    re.escape(oi) + r'\.trace\.(\w+)[ \t]*$', old, re.M)
                bulk = re.search(r'^([ \t]+)connect (\w+), ' + re.escape(oi) +
                                 r'\.trace[ \t]*$', new, re.M)
                assert bulk and len(fields) == 9 and len({d for _, d, _, _ in fields}) == 1
                assert all(i == bulk[1] and f == g for i, _, f, g in fields)
                assert {f for _, _, f, _ in fields} == {
                    'valid', 'iaddr', 'insn', 'priv', 'exception', 'interrupt', 'cause', 'tval', 'wdata'}
                temps[bulk[2]] = fields[0][1]
                expanded = '\n'.join(i + 'connect ' + bulk[2] + '.' + f + ', ' + oi +
                                     '.trace.' + f for i, _, f, _ in fields)
                new = new[:bulk.start()] + expanded + new[bulk.end():]
        for ni, oi in temps.items():
            new = re.sub(r'\b' + re.escape(ni) + r'\b', oi, new)
        if old != new:
            (output / (name + '.diff')).write_text(''.join(difflib.unified_diff(
                old.splitlines(True), new.splitlines(True))))
            raise AssertionError('Nonadapter statements differ: ' + name)
        changes.append({'module': name, 'adapter_instance_names': mapping,
                        'nested_adapter_instances': nested, 'pop_result_wire_names': temps})
    assert all(digest(p) == h for p, h in pins.items())
    record = {'status': 'passed', 'input_sha256': pins,
              'identical_nonadapter_definitions': same, 'reference_renamed_definitions': changes,
              'original_DPI_definitions': sorted(oldadapters), 'new_source_shim_definitions': sorted(newadapters),
              'scope': 'All reachable DigitalTop nonadapter definitions, including nested instances. '
                       'Only exact adapter names, BlackBox io flattening, pop helper wire names and '
                       'equivalent nine-field pop-result bulk expansion normalized. All remaining '
                       'types, ports, constants, clocks, resets and statements identical. '
                       'Adapter and native host transport/runtime equivalence remain separate requirements.',
              'full_matrix_complete': False}
    (output / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Nonadapter hardware fidelity:', same, 'identical definitions;', len(changes), 'reference changes')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--adapted', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    verify(args.original, args.adapted, args.output)

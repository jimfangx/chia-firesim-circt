#!/usr/bin/env python3
"""Compare complete reachable FIRRTL definitions, ignoring source locations only.

This compares original frontend hardware before native transforms. It does not
normalize port types, statements, names, widths, constants, clocks, or resets.
It is a structural source-fidelity check, not an RTL behavioral-equivalence test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

MODULE = re.compile(r'^  (module|extmodule)\s+(\S+)\s*:')
INSTANCE = re.compile(r'^\s+inst\s+(\S+)\s+of\s+(\S+)(?:\s|$)')
LOCATION = re.compile(r' @\[[^\]]*\]')


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def collect(path):
    modules, current, hasher = {}, None, None

    def finish():
        if current is not None:
            current['sha256'] = hasher.hexdigest()

    with Path(path).open() as stream:
        for raw in stream:
            line = LOCATION.sub('', raw)
            if match := MODULE.match(line):
                finish()
                assert match[2] not in modules, 'Duplicate module: ' + match[2]
                current = modules[match[2]] = {'external': match[1] == 'extmodule', 'instances': []}
                hasher = hashlib.sha256()
            if current is None:
                continue
            hasher.update(line.encode())
            if match := INSTANCE.match(line):
                current['instances'].append({'instance': match[1], 'module': match[2]})
            elif re.match(r'^\s+inst\s+', line):
                raise ValueError('Unrecognized instance syntax: ' + line.strip())
    finish()
    return modules


def reachable(modules, root):
    seen, queue = set(), [root]
    while queue:
        name = queue.pop()
        if name not in modules:
            raise ValueError('Unresolved reachable module: ' + name)
        if name in seen:
            continue
        seen.add(name)
        queue.extend(i['module'] for i in modules[name]['instances'])
    return seen


def compare(before, after, root):
    before, after = Path(before), Path(after)
    inputs = {str(p.resolve()): digest(p) for p in [before, after]}
    a, b = collect(before), collect(after)
    ra, rb = reachable(a, root), reachable(b, root)
    changed = sorted(n for n in ra & rb if a[n] != b[n])
    removed, added = sorted(ra - rb), sorted(rb - ra)
    assert all(digest(p) == h for p, h in inputs.items()), 'Frontend input changed during comparison'
    return {'status': 'passed' if not (changed or removed or added) else 'fidelity_gap',
            'root': root, 'identical_reachable_definitions': sum(a[n] == b[n] for n in ra & rb),
            'changed_definitions': changed, 'removed_definitions': removed, 'added_definitions': added,
            'original_definitions': {n: a[n] for n in sorted(ra)},
            'adapted_definitions': {n: b[n] for n in sorted(rb)},
            'input_sha256': inputs, 'comparison_tool_sha256': digest(__file__),
            'scope': 'Complete reachable original frontend module definitions and instance graph. Only source-location annotations removed. Clock/reset types, constants, statements, widths, names, and ports retained. No behavioral equivalence or native compile claim.',
            'full_matrix_complete': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--root', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Choose a new comparison output')
    result = compare(args.before, args.after, args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['status', 'root', 'identical_reachable_definitions',
                                           'changed_definitions', 'removed_definitions', 'added_definitions']}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())

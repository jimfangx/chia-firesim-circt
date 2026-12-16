#!/usr/bin/env python3
"""Preserve the original TestChip TLCTCTester elaboration's random workload.

TLCTCTester constructs a fresh scala.util.Random and emits four workload tables.
Independent elaborations therefore have different constants even with the same
Config. Copy only those table literals from the original source elaboration;
require exact whole-target fidelity before publishing the adapted FIRRTL.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from hardware_fidelity import compare

MODULE = re.compile(r'^  (?:module|extmodule)\s+(\S+)\s*:')
TABLE = re.compile(r'^(\s+connect (data_vec|raw_addr_vec|rw_vec|size_vec)\[(\d+)\], UInt<(\d+)>\()(0h[0-9a-fA-F]+)(\))')
EXPECTED = {'TLCTCTester', 'TLCTCTester_1'}
WIDTHS = {'data_vec': 64, 'raw_addr_vec': 10, 'rw_vec': 1, 'size_vec': 3}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tables(text):
    module, values = None, {}
    for line in text.splitlines(keepends=True):
        if match := MODULE.match(line):
            module = match[1]
        if module in EXPECTED and (match := TABLE.match(line)):
            key = module, match[2], int(match[3])
            if key in values:
                raise ValueError('Duplicate randomized address-table entry')
            values[key] = (int(match[4]), match[5])
    if set(values) != {(name, table, i) for name in EXPECTED
                       for table in WIDTHS for i in range(32)}:
        raise ValueError('Expected four original 32-entry tables in each of two TLCTCTesters')
    for (_, table, _), (width, value) in values.items():
        number = int(value[2:], 16)
        if width != WIDTHS[table] or number >= 1 << width or \
                (table == 'size_vec' and number not in (4, 5)):
            raise ValueError('Unexpected original workload-table width or range')
    return values


def freeze(original, adapted, output):
    original, adapted, output = map(Path, (original, adapted, output))
    if output.exists() or original.resolve() == output.resolve() or adapted.resolve() == output.resolve():
        raise ValueError('Choose a fresh output; source elaborations are immutable')
    pins = {str(p.resolve()): digest(p) for p in [original, adapted, Path(__file__)]}
    source = original.read_bytes().decode()
    before = adapted.read_bytes().decode()
    reference, current = tables(source), tables(before)
    if reference.keys() != current.keys() or any(reference[k][0] != current[k][0] for k in reference):
        raise ValueError('Original and adapted address-table layouts differ')
    changed, replacements, module, lines = [], 0, None, []
    for line in before.splitlines(keepends=True):
        if match := MODULE.match(line):
            module = match[1]
        if module in EXPECTED and (match := TABLE.match(line)):
            table, index = match[2], int(match[3])
            value = reference[module, table, index][1]
            replacements += 1
            if value != match[5]:
                changed.append({'module': module, 'table': table, 'index': index,
                                'independent_adaptation_draw': match[5],
                                'preserved_original_draw': value})
            line = line[:match.start(5)] + value + line[match.end(5):]
        lines.append(line)
    assert replacements == 256
    output.parent.mkdir(parents=True, exist_ok=True)
    # A private staged file is never a published input until full fidelity
    # succeeds; arbitrary parameter, assertion or implementation differences
    # are not repaired or normalized by this adapter.
    staged = output.with_name(output.name + '.staged')
    if staged.exists():
        raise ValueError('Staged output already exists')
    try:
        staged.write_bytes(''.join(lines).encode())
        fidelity = compare(original, staged, 'TestHarness')
        if fidelity['status'] != 'passed':
            raise ValueError('Differences beyond the original random tables: ' +
                             repr(fidelity['changed_definitions']))
        if not EXPECTED.issubset(fidelity['original_definitions']):
            raise ValueError('Original TLCTCTesters are not reachable from TestHarness')
        assert all(digest(p) == h for p, h in pins.items())
        staged.rename(output)
    finally:
        if staged.exists():
            staged.unlink()
    return {'status': 'passed', 'original_workload_table_entries_preserved': replacements,
            'changed_independent_random_draws': changed,
            'identical_original_harness_definitions': fidelity['identical_reachable_definitions'],
            'input_sha256': pins, 'output': str(output.resolve()),
            'output_sha256': digest(output),
            'scope': 'Only the four workload-table literals in two TLCTCTesters use the exact original elaboration draws. All other adapted bytes retained. Whole reachable source TestHarness fidelity required before publication. No source-class, runtime or native support claim.',
            'full_matrix_complete': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--adapted', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    if args.receipt.exists():
        raise ValueError('Choose a fresh receipt')
    result = freeze(args.original, args.adapted, args.output)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['status', 'original_workload_table_entries_preserved', 'identical_original_harness_definitions']}))

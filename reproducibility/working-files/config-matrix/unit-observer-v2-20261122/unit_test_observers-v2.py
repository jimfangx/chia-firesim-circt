#!/usr/bin/env python3
"""Opt-in observers for existing standalone unit-test signals and print sites.

Only annotations change, including the embedded CHIRRTL mirror when present.
All module definitions, workloads, clocks, resets, assertions and printf
statements stay byte-identical.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from hardware_fidelity import collect, reachable

AUTO = 'midas.InternalAutoCounterFirrtlAnnotation'
PRINT = 'midas.targetutils.SynthPrintfAnnotation'
LABEL = 'configmatrix_unit_success_cycles'
MODULE = re.compile(r'^  (?:module|extmodule)\s+(\S+)\s*:')
PRINTF_NAME = re.compile(r'\)\s*:\s*([A-Za-z_][A-Za-z0-9_$]*)\s*(?:@\[[^\]]*\])?\s*$')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def instrument(directory):
    """Apply to a new/copied elaboration before its resource snapshot/hash."""
    directory = Path(directory)
    fir, annotations = directory / 'FireSim.fir', directory / 'FireSim.anno.json'
    before_fir, before_annotations = fir.read_bytes(), annotations.read_bytes()
    text = before_fir.decode()
    root = re.search(r'^circuit\s+(\S+)\s*:', text, re.M)
    if not root:
        raise ValueError('Missing original FIRRTL circuit')
    circuit = root[1]
    modules = collect(fir)
    if 'TestHarness' not in modules or modules['TestHarness']['external']:
        raise ValueError('Expected the original internal unit-test TestHarness')
    inside = reachable(modules, 'TestHarness')
    tree = reachable(modules, circuit)
    uses = [i for name in tree for i in modules[name]['instances']
            if i['module'] == 'TestHarness']
    if len(uses) != 1:
        raise ValueError('Expected exactly one original TestHarness instance')
    current, ports, prints = None, [], []
    for line in text.splitlines():
        if match := MODULE.match(line):
            current = match[1]
        if current == 'TestHarness':
            ports.append(line)
        if current in inside and re.match(r'^\s*printf\(', line):
            match = PRINTF_NAME.search(line)
            if not match:
                raise ValueError('Original printf has no unambiguous statement target')
            prints.append(f'~{circuit}|{current}>{match[1]}')
    harness = '\n'.join(ports)
    if not re.search(r'^\s*input clock\s*:\s*Clock(?:\s|$)', harness, re.M) or \
       not re.search(r'^\s*input reset\s*:\s*UInt<1>(?:\s|$)', harness, re.M) or \
       not re.search(r'^\s*output io\s*:\s*\{\s*success\s*:\s*UInt<1>\s*\}', harness, re.M):
        raise ValueError('Original TestHarness clock, synchronous reset or success type differs')
    if not prints or len(set(prints)) != len(prints):
        raise ValueError('Missing or duplicate original printf statement targets')
    original = json.loads(before_annotations)
    if not isinstance(original, list):
        raise ValueError('Expected an annotation array')
    if any(a.get('label') == LABEL for a in original):
        raise ValueError('Observer label already exists; do not apply twice')
    prefix = f'~{circuit}|TestHarness>'
    event = {'class': AUTO, 'target': prefix + 'io.success',
             'clock': prefix + 'clock', 'reset': prefix + 'reset',
             'label': LABEL,
             'description': 'Original UnitTest success-high cycles, excluding its synchronous reset',
             'opType': {'class': 'midas.targetutils.PerfCounterOps$Accumulate$'},
             'coverGenerated': False}
    existing = {a.get('target') for a in original if a.get('class') == PRINT}
    added_prints = [{'class': PRINT, 'target': p} for p in prints if p not in existing]
    after = original + [event] + added_prints
    encoded = (json.dumps(after, indent=2) + '\n').encode()
    after_fir = before_fir
    embedded_updated = False
    header = re.search(r'(?m)^circuit[^\n]*:\s*%\[', text)
    if header:
        start = header.end()
        while start < len(text) and text[start].isspace():
            start += 1
        embedded, end = json.JSONDecoder().raw_decode(text, start)
        if text[end:end + 1] != ']' or embedded != original:
            raise ValueError('Original embedded and sidecar annotation mirrors differ')
        after_fir = (text[:start] + json.dumps(after, indent=2) + text[end:]).encode()
        embedded_updated = True
    definitions = re.search(r'(?m)^  (?:module|extmodule)\s+', text)
    assert definitions is not None
    original_definitions = text[definitions.start():].encode()
    changed_text = after_fir.decode()
    changed_definitions = re.search(r'(?m)^  (?:module|extmodule)\s+', changed_text)
    assert changed_definitions and changed_text[changed_definitions.start():].encode() == original_definitions
    # Validate everything before publishing either annotation handoff.
    assert fir.read_bytes() == before_fir and annotations.read_bytes() == before_annotations
    fir.write_bytes(after_fir)
    annotations.write_bytes(encoded)
    mirror = directory / 'FireSim.frontend.anno.json'
    if mirror.exists():
        mirror.write_bytes(encoded)
    return {'status': 'passed', 'original_fir_sha256': hashlib.sha256(before_fir).hexdigest(),
            'fir_byte_identical': after_fir == before_fir,
            'instrumented_fir_sha256': hashlib.sha256(after_fir).hexdigest(),
            'module_definitions_byte_identical': True,
            'module_definitions_sha256': hashlib.sha256(original_definitions).hexdigest(),
            'embedded_annotation_mirror_updated': embedded_updated,
            'original_annotations_sha256': hashlib.sha256(before_annotations).hexdigest(),
            'instrumented_annotations_sha256': hashlib.sha256(encoded).hexdigest(),
            'original_annotation_count': len(original),
            'source_printf_definition_targets': prints,
            'new_source_printf_selections': len(added_prints),
            'original_success_observer': event,
            'observer_source_sha256': digest(__file__),
            'scope': 'Opt-in annotation-only observation of the existing original TestHarness success and all reachable original printf statements. Original annotation entries retained in order, every module definition byte unchanged. Embedded annotation mirror updated when present. Counter modes and print synthesis still follow compiler options; native/SDK/behavior and feature activation require separate verification.',
            'full_matrix_complete': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Choose a fresh output; original elaborations are immutable')
    source_pins = {str(p.resolve()): digest(p) for p in args.source.rglob('*') if p.is_file()}
    shutil.copytree(args.source, args.output)
    result = instrument(args.output)
    result['source_input_sha256'] = source_pins
    assert all(digest(p) == h for p, h in source_pins.items())
    (args.output / 'observer-receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['status', 'module_definitions_byte_identical', 'embedded_annotation_mirror_updated', 'new_source_printf_selections']}))

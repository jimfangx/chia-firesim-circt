#!/usr/bin/env python3
"""Inventory additional libraries using the original standalone UnitTestSuite.

Reuse unittest_matrix.py's source-preserving harness and runner. Discovery does
not establish that a source's clock generators, trace files or DPI peripherals
already have a faithful FPGA/host implementation.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import zipfile

import matrix
from chipyard_matrix import verify_sources

ROOT = Path(__file__).resolve().parents[2]
PREFIXES = ('testchipip.test.', 'radiance.unittest.')


def inventory(args):
    parent = json.loads(args.parent.read_text())
    verify_sources(parent)
    audit = json.loads(args.source_audit.read_text())
    assert audit['status'] == 'passed' and audit['returncode'] == 0
    assert audit['all_invocations_finished'] and audit['inputs_unchanged']
    assert all(matrix.digest(p) == h for p, h in audit['input_sha256'].items())
    assert parent['frontend'] in audit['input_sha256']
    assert matrix.digest(parent['frontend']) == parent['frontend_sha256']
    # Independently recheck the actual isolated class files against the exact
    # tested parent JAR, rather than trusting the summary's successful count.
    classes = args.source_audit.parent / 'classes'
    with zipfile.ZipFile(parent['frontend']) as jar:
        matches = {str(p.relative_to(classes)):
                   hashlib.sha256(p.read_bytes()).digest() ==
                   hashlib.sha256(jar.read(str(p.relative_to(classes)))).digest()
                   for p in classes.rglob('*.class')}
    assert matches and all(matches.values())
    assert len(matches) == audit['compiled_classes'] == audit['byte_identical_classes']
    declaration = parent['class_declarations']
    assert matrix.digest(declaration['path']) == declaration['sha256']
    rows = json.loads(Path(declaration['path']).read_text())['configs']
    targets, fragments = [], []
    for row in rows:
        if row['generated'] or not row['name'].startswith(PREFIXES):
            continue
        result = dict(row)
        if row['abstract'] or not row['noarg']:
            result.update(classification='parameterized_fragment',
                          reason='Explicit constructor choices remain pending; no duration or lane count inferred.')
            fragments.append(result)
        else:
            assert row['name'].replace('.', '/') + '.class' in matches
            result.update(configs=[row['name']], eligibility='candidate',
                          standalone_top_module='configmatrix.RocketUnitTestFireSimHarness',
                          original_top_module='chipyard.unittest.TestHarness',
                          source_role='test_selector' if row['name'].rsplit('.', 1)[-1].startswith('With') else 'named_test_configuration',
                          adaptation='Wrap the original UnitTestSuite harness; retain original test list, clock generators, trace files, parameters, duration, assertions and completion signal.',
                          reason='Paired source fidelity, parameter completeness, faithful host interfaces, native compilation and SDK/resource checks remain separate requirements.')
            targets.append(result)
    data = copy.deepcopy(parent)
    data['inherited_standalone_unit_targets'] = data.pop('targets')
    data['inherited_standalone_unit_fragments'] = data.pop('fragments', [])
    # Existing inherited Chipyard records remain present as well.
    data.update(targets=targets, fragments=fragments,
                additional_unit_parent_inventory={'path': str(args.parent.resolve()), 'sha256': matrix.digest(args.parent)},
                additional_unit_source_audit={'path': str(args.source_audit.resolve()), 'sha256': matrix.digest(args.source_audit)},
                additional_unit_source_class_matches=len(matches),
                additional_unit_inventory_tool_sha256=matrix.digest(__file__),
                source_assessment_notes=[
                    'ClockUtil tests retain independent simulation clocks and real-time period monitors; faithful clock/host modeling needs assessment.',
                    'Coalescing logger tests retain original trace-file DPI stimulus; no constant or alternate workload is substituted.',
                    'The original synthesis-dummy selector currently ignores its nLanes argument and constructs nMemLanes=4. Named lane variants must be audited as emitted, without silently changing their hardware.',
                    'Radiance TestDurationMultiplier is a distinct parameter key from the Rocket Chip key.'],
                scope='All additional TestChip and Radiance standalone unit Config declarations, including source selectors and parameterized fragments. Original wrapper/frontend unchanged; parent target records retained. Discovery and class freshness are not native support or host-adaptation completion claims.')
    for name in audit['input_sha256']:
        path = Path(name)
        if path.suffix in ('.scala', '.py') and path.is_relative_to(ROOT):
            data['sources'][str(path.relative_to(ROOT))] = matrix.digest(path)
    data['sources'][str(Path(__file__).resolve().relative_to(ROOT))] = matrix.digest(__file__)
    data['planned_rows'] = len(targets) * len(data['platforms']) * math.prod(map(len, data['axes'].values()))
    verify_sources(data)
    args.output.mkdir(parents=True, exist_ok=False)
    matrix.write_json(args.output / 'inventory.json', data)
    print(json.dumps({'additional_noarg_candidates': len(targets), 'parameterized_fragments': len(fragments), 'source_class_byte_matches': len(matches)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--source-audit', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    inventory(parser.parse_args())

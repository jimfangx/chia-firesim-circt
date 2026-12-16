#!/usr/bin/env python3
"""Inventory and compile original Rocket Chip standalone UnitTestSuite configs.

Every public no-argument Config declaration is retained, including selectors
whose independent parameter requirements still need an audit. No durations,
traffic generators, assertions, printf statements or completion logic changed.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import sys
import zipfile

import classfile_inventory
import control_matrix
import extended_matrix
import matrix
from chipyard_matrix import verify_sources

ROOT = Path(__file__).resolve().parents[2]
TOP = 'configmatrix.RocketUnitTestFireSimHarness'
PREFIX = 'freechips.rocketchip.unittest.'


def inventory(args):
    control_matrix.check_runners()
    parent = json.loads(args.parent.read_text())
    verify_sources(parent)
    layer = json.loads(args.frontend_receipt.read_text())
    build_path = args.frontend_receipt.parent / 'build-result.json'
    build = json.loads(build_path.read_text())
    assert build['returncode'] == 0 and build['all_invocations_finished'] and build['inputs_unchanged']
    assert build['current_source_classes'] == build['current_source_byte_identical_classes'] > 0
    assert all(matrix.digest(p) == h for p, h in build['input_sha256'].items())
    assert layer['base'] == parent['frontend'] and layer['base_sha256'] == parent['frontend_sha256']
    assert matrix.digest(layer['frontend']) == layer['frontend_sha256']
    import hashlib
    with zipfile.ZipFile(layer['frontend']) as jar:
        for name, sha in layer['class_sha256'].items():
            assert hashlib.sha256(jar.read(name)).hexdigest() == sha
    args.output.mkdir(parents=True, exist_ok=False)
    declarations = classfile_inventory.inventory(layer['frontend'])
    declaration_file = args.output / 'class-declarations.json'
    matrix.write_json(declaration_file, declarations)
    targets, fragments = [], []
    for row in declarations['configs']:
        if row['generated'] or not row['name'].startswith(PREFIX):
            continue
        result = dict(row)
        if row['abstract'] or not row['noarg']:
            result.update(classification='parameterized_fragment',
                          reason='Constructor parameters require explicit source-preserving choices; no value inferred.')
            fragments.append(result)
        else:
            result.update(configs=[row['name']], standalone_top_module=TOP,
                          original_top_module='chipyard.unittest.TestHarness',
                          eligibility='candidate',
                          source_role='test_selector' if row['name'].rsplit('.', 1)[-1].startswith('With') else 'named_test_configuration',
                          adaptation='Wrap the unchanged original UnitTestSuite TestHarness with single-domain clock/reset and GroundTestBridge on original io.success. Preserve original parameters, durations, stimulus, assertions and printf.',
                          reason='Requires original-harness fidelity, parameter completeness, native compilation and SDK/resource checks.')
            targets.append(result)
    source_files = list((ROOT / 'generators/rocket-chip/src/main/scala/unittest').glob('*.scala'))
    source_files += list((ROOT / 'generators/chipyard/src/main/scala/unittest').glob('*.scala'))
    source_files += [ROOT / 'automation/config_matrix/reference/UnitTestFireSimHarness.scala', Path(__file__).resolve()]
    data = copy.deepcopy(parent)
    # A separate inventory adds this family without replacing or rewriting the
    # parent target records or its completed native/SDK receipts.
    data['inherited_target_records'] = data.pop('targets')
    data['inherited_fragment_records'] = data.pop('fragments', [])
    data.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'],
                targets=targets, fragments=fragments,
                parent_inventory={'path': str(args.parent.resolve()), 'sha256': matrix.digest(args.parent)},
                standalone_source_inputs={str(p.relative_to(ROOT)): matrix.digest(p) for p in source_files},
                class_declarations={'path': str(declaration_file.resolve()), 'sha256': matrix.digest(declaration_file)},
                unit_test_runner_sha256=matrix.digest(__file__),
                unit_test_control_runner_sha256=matrix.digest(ROOT / 'automation/config_matrix/control_matrix.py'),
                original_source_class_count=build['current_source_classes'],
                frontend_layer_evidence={str(p.resolve()): matrix.digest(p) for p in [args.frontend_receipt, build_path]},
                scope='Original Rocket Chip standalone unit-test Config declarations, including all no-argument test selectors and pending parameterized fragments. Same original Chipyard TestHarness/UnitTestSuite, source tests/durations/checks/success retained. Source selectors with missing parameters remain unresolved rather than excluded by name. All parent target/fragment records retained separately; full Chipyard/FireSim/platform crossbar incomplete.')
    data['sources'].update(data['standalone_source_inputs'])
    data['planned_rows'] = len(targets) * len(data['platforms']) * math.prod(map(len, data['axes'].values()))
    verify_sources(data)
    matrix.write_json(args.output / 'inventory.json', data)
    print(json.dumps({'noarg_candidates': len(targets), 'named_test_configs': sum(t['source_role'] == 'named_test_configuration' for t in targets), 'parameterized_fragments': len(fragments), 'parent_targets_retained': len(data['inherited_target_records'])}))


def run():
    control_matrix.check_runners()
    manifest = json.loads(Path(sys.argv[sys.argv.index('--inventory') + 1]).read_text())
    declarations, pins = verify_sources(manifest)
    assert matrix.digest(__file__) == manifest['unit_test_runner_sha256']
    assert matrix.digest(ROOT / 'automation/config_matrix/control_matrix.py') == manifest['unit_test_control_runner_sha256']
    assert matrix.digest(manifest['frontend']) == manifest['frontend_sha256']
    records = {t['name']: t for t in manifest['targets']}
    matrix.sources = lambda: (declarations, dict(pins))
    extended_matrix.install_parameters()
    control_matrix.install_control_parameters()
    original_execute = matrix.execute

    def execute(command, directory, timeout, env):
        if 'chipyard.Generator' not in command:
            return original_execute(command, directory, timeout, env)
        command = command.copy()
        configs = command[command.index('--configs') + 1].split(',')
        assert len(configs) == 1 and configs[0] in records
        command[command.index('--top-module') + 1] = records[configs[0]]['standalone_top_module']
        result = original_execute(command, directory, timeout, env)
        result.update(frontend_top_module=TOP, original_top_module='chipyard.unittest.TestHarness', working_directory=str(ROOT))
        return result

    matrix.execute = execute
    matrix.__file__ = str(Path(__file__).resolve())
    return matrix.main()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'inventory':
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('command', choices=['inventory'])
        parser.add_argument('--parent', type=Path, required=True)
        parser.add_argument('--frontend-receipt', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        return inventory(parser.parse_args())
    if '--inventory' not in sys.argv:
        raise SystemExit('Supply run --inventory')
    return run()


if __name__ == '__main__':
    main()

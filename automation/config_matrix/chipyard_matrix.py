#!/usr/bin/env python3
"""Preserve source-specific standalone Chipyard harness behavior in the matrix.

This companion keeps active base runners and inventories immutable. Frontend
overlay sources remain pinned alongside ordinary source declarations.
"""
import argparse
import json
from pathlib import Path
import sys
import zipfile

import control_matrix
import extended_matrix
import matrix
from classfile_inventory import read_class

ROOT = Path(__file__).resolve().parents[2]
RECIPES = {
    'chipyard.CustomIOChipTopRocketConfig': {
        'prepend': ['chipyard.example.WithCustomIOCells'],
        'reason': 'Retain original CustomIOCellParams above default FireSim models; original CustomChipTop explicitly checks custom input and generic output cell classes.'},
    'chipyard.LLCChipletConfig': {
        'prepend': ['configmatrix.WithStandaloneLLCChipletFireSimAdapters'],
        'replace_cli_fragments': ['chipyard.harness.WithSerialTLTiedOff'],
        'reason': 'Retain the original standalone credited SerialTL tieoff; do not attach an incompatible default TSI/SerialRAM binder.'},
    'chipyard.UARTTSIRocketConfig': {
        'prepend': ['configmatrix.WithStandaloneUARTTSIFireSimAdapters'],
        'reason': 'Replace original raw UARTAdapter with UARTBridge on the original harness sampling clock, retaining the source separate SerialTL tieoff and2MHz target clock.'},
    'chipyard.GPIORocketConfig': {
        'prepend': ['firechip.chip.WithFireSimGPIOBridge'],
        'reason': 'Use the separately source-validated digital GPIO pin model and existing PeekPoke controller; preserve the original GPIO peripheral, pin input enables, and all output controls.'},
}


def verify_sources(manifest, source_function=None):
    source_function = matrix.sources if source_function is None else source_function
    declarations, current = source_function()
    pins = manifest['sources']
    if any(pins.get(path) != sha for path, sha in current.items()):
        raise ValueError('Current inventoried declaration sources differ; regenerate and review the inventory')
    for path, sha in pins.items():
        if matrix.digest(ROOT / path) != sha:
            raise ValueError('Pinned frontend/overlay source changed: ' + path)
    return declarations, dict(pins)


def inventory(args):
    control_matrix.check_runners()
    parent = json.loads(args.parent.read_text())
    verify_sources(parent)
    layer = json.loads(args.frontend_receipt.read_text())
    build_path = args.frontend_receipt.parent / 'build-result.json'
    build = json.loads(build_path.read_text())
    assert build['returncode'] == 0 and build['inputs_unchanged']
    assert all(matrix.digest(p) == h for p, h in build['input_sha256'].items())
    assert layer['base'] == parent['frontend']
    assert layer['base_sha256'] == parent['frontend_sha256'] == matrix.digest(layer['base'])
    assert matrix.digest(layer['frontend']) == layer['frontend_sha256']
    with zipfile.ZipFile(layer['frontend']) as jar:
        for name, sha in layer['class_sha256'].items():
            import hashlib
            assert hashlib.sha256(jar.read(name)).hexdigest() == sha
        for recipe in RECIPES.values():
            for name in recipe['prepend']:
                entry = name.replace('.', '/') + '.class'
                assert entry in jar.namelist(), 'Frontend lacks recipe class: ' + name
                declaration = read_class(jar.read(entry))
                assert declaration['noarg'] and not declaration['abstract'], 'Recipe class lacks a public no-argument constructor: ' + name
    data = dict(parent)
    data['targets'] = [dict(t) for t in parent['targets']]
    changes = {}
    for target in data['targets']:
        recipe = RECIPES.get(target['name'])
        if recipe is None:
            continue
        original = target['configs']
        remaining = [n for n in original if n not in recipe.get('replace_cli_fragments', [])]
        prepend = [n for n in recipe['prepend'] if n not in remaining]
        target['configs'] = prepend + remaining
        target['adaptation'] += ' ' + recipe['reason']
        changes[target['name']] = dict(recipe, original_configs=original,
                                      adapted_configs=target['configs'])
    helper = ROOT / 'automation/config_matrix/reference/StandaloneUARTTSIFireSimAdapters.scala'
    data['sources'] = dict(parent['sources'])
    data['sources'][str(helper.relative_to(ROOT))] = matrix.digest(helper)
    # Keep the actual isolated frontend's source repairs, including immutable
    # reference snapshots, rather than dropping overlay pins to match the
    # base declaration scanner's narrower list.
    for path, sha in build['input_sha256'].items():
        source = Path(path)
        if source.suffix in ('.scala', '.py') and source.is_relative_to(ROOT):
            data['sources'][str(source.relative_to(ROOT))] = sha
    data.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'],
                parent_inventory={'path': str(args.parent.resolve()), 'sha256': matrix.digest(args.parent)},
                frontend_layer_evidence={str(p.resolve()): matrix.digest(p) for p in [args.frontend_receipt, build_path]},
                source_specific_adaptations=changes,
                composition_runner_sha256=matrix.digest(__file__),
                composition_control_runner_sha256=matrix.digest(ROOT / 'automation/config_matrix/control_matrix.py'))
    data['scope'] += ' Source-specific custom IO-cell, standalone serial tieoff, raw UART-TSI, and GPIO compositions; all original target records retained. Each adapted target still requires fidelity, native, and SDK verification.'
    args.output.mkdir(parents=True, exist_ok=False)
    matrix.write_json(args.output / 'inventory.json', data)
    print(json.dumps({'retained_target_records': len(data['targets']), 'adapted_target_recipes': sorted(changes),
                      'frontend_sha256': data['frontend_sha256']}))


def run():
    control_matrix.check_runners()
    manifest = json.loads(Path(sys.argv[sys.argv.index('--inventory') + 1]).read_text())
    assert manifest['composition_runner_sha256'] == matrix.digest(__file__)
    assert manifest['composition_control_runner_sha256'] == matrix.digest(ROOT / 'automation/config_matrix/control_matrix.py')
    for path, sha in manifest['frontend_layer_evidence'].items():
        assert matrix.digest(path) == sha
    original_sources = matrix.sources
    verify_sources(manifest, original_sources)

    def sources():
        return verify_sources(manifest, original_sources)

    matrix.sources = sources
    extended_matrix.install_parameters()
    control_matrix.install_control_parameters()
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
        raise SystemExit('Supply run --inventory with an adapted Chipyard inventory')
    return run()


if __name__ == '__main__':
    main()

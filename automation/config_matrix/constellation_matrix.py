#!/usr/bin/env python3
"""Inventory and run original standalone Constellation test configurations.

Each configuration uses its original native, TL, or AXI4 test harness. The
FireSim wrapper preserves its traffic generators, checks, and success signal.
Evaluation configurations and argument-taking fragments stay explicitly pending.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

import classfile_inventory
import control_matrix
import extended_matrix
import matrix

ROOT = Path(__file__).resolve().parents[2]
FAMILIES = {
    'constellation/test/NoCTesterConfig': ('native', 'configmatrix.NativeNoCFireSimHarness'),
    'constellation/test/TLNoCTesterConfig': ('tl', 'configmatrix.TLNoCFireSimHarness'),
    'constellation/test/AXI4NoCTesterConfig': ('axi4', 'configmatrix.AXI4NoCFireSimHarness'),
    'constellation/test/NoCEvalConfig': ('eval', None),
}


def inventory(args):
    control_matrix.check_runners()
    args.output.mkdir(parents=True, exist_ok=False)
    declarations = classfile_inventory.inventory(args.frontend)
    matrix.write_json(args.output / 'class-declarations.json', declarations)
    classes = {c['internal_name']: c for c in declarations['configs']}
    parent = json.loads(args.parent.read_text())
    data = {k: v for k, v in parent.items() if not k.startswith('library_')}
    inputs = {str(p.relative_to(ROOT)): matrix.digest(p)
              for p in (ROOT / 'generators/constellation').rglob('*.scala')}
    helper = ROOT / 'automation/config_matrix/reference/ConstellationFireSimHarness.scala'
    inputs[str(helper.relative_to(ROOT))] = matrix.digest(helper)
    targets, fragments = [], []
    for declaration in declarations['configs']:
        if not declaration['name'].startswith('constellation.test.') or declaration['generated']:
            continue
        row = dict(declaration)
        chain, current = [], declaration
        while current:
            chain.append(current['internal_name'])
            current = classes.get(current['superclass'])
        family, top = next((FAMILIES[n] for n in chain if n in FAMILIES), ('unresolved', None))
        row.update(family=family, superclass_chain=chain)
        if declaration['abstract'] or not declaration['noarg']:
            row.update(classification='composition_fragment',
                       reason='No public standalone no-argument constructor; parameter choices and compositions remain pending.')
            fragments.append(row)
            continue
        row.update(configs=[row['name']], standalone_top_module=top,
                   eligibility='candidate' if top else 'unresolved',
                   reason='Requires original-harness fidelity and native compilation checks.' if top else
                          'Original evaluation harness has simulator-backed traffic sources; source eligibility audit and faithful adaptation remain pending.')
        targets.append(row)
    data.update(frontend=str(args.frontend.resolve()), frontend_sha256=matrix.digest(args.frontend),
                targets=targets, fragments=fragments,
                parent_inventory={'path': str(args.parent.resolve()), 'sha256': matrix.digest(args.parent)},
                standalone_source_inputs=inputs,
                class_declarations={'path': str((args.output / 'class-declarations.json').resolve()),
                                    'sha256': matrix.digest(args.output / 'class-declarations.json')},
                runner={'path': str(Path(__file__).resolve()), 'sha256': matrix.digest(__file__),
                        'control_runner_sha256': matrix.digest(ROOT / 'automation/config_matrix/control_matrix.py')},
                scope='Original standalone Constellation native, TileLink, AXI4, and evaluation configurations. All source-declared runtime classes retained as targets or pending parameterized fragments. Evaluation eligibility and numeric/composition choices remain pending. Finite compiler axes inherited without target changes.')
    data['planned_rows'] = len(targets) * len(data['platforms']) * math.prod(map(len, data['axes'].values()))
    matrix.write_json(args.output / 'inventory.json', data)
    print(json.dumps({'target_families': dict(Counter(t['family'] for t in targets)),
                      'pending_fragments': len(fragments), 'planned_rows': data['planned_rows']}))


def run():
    control_matrix.check_runners()
    manifest = json.loads(Path(sys.argv[sys.argv.index('--inventory') + 1]).read_text())
    for path, sha in manifest['standalone_source_inputs'].items():
        assert matrix.digest(ROOT / path) == sha, 'Standalone source changed: ' + path
    if matrix.digest(ROOT / 'automation/config_matrix/control_matrix.py') != manifest['runner']['control_runner_sha256']:
        raise RuntimeError('Review changed control parameter runner')
    selected = [sys.argv[i + 1] for i, value in enumerate(sys.argv) if value == '--target']
    records = {t['name']: t for t in manifest['targets']}
    pending = [t for t, row in records.items() if (not selected or t in selected) and not row['standalone_top_module']]
    if pending:
        raise ValueError('These original standalone harness adaptations remain pending; select implemented targets explicitly: ' + ', '.join(pending))
    extended_matrix.install_parameters()
    control_matrix.install_control_parameters()
    original_execute = matrix.execute

    def execute(command, directory, timeout, env):
        if 'chipyard.Generator' not in command:
            return original_execute(command, directory, timeout, env)
        command = command.copy()
        configs = command[command.index('--configs') + 1].split(',')
        assert len(configs) == 1 and configs[0] in records
        top = records[configs[0]]['standalone_top_module']
        assert top is not None
        command[command.index('--top-module') + 1] = top
        result = original_execute(command, directory, timeout, env)
        result.update(frontend_top_module=top, working_directory=str(ROOT))
        return result

    matrix.execute = execute
    matrix.__file__ = str(Path(__file__).resolve())
    return matrix.main()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'inventory':
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('command', choices=['inventory'])
        parser.add_argument('--parent', type=Path, required=True)
        parser.add_argument('--frontend', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        return inventory(parser.parse_args())
    if '--inventory' not in sys.argv:
        raise SystemExit('Supply run --inventory and explicit implemented --target selections')
    return run()


if __name__ == '__main__':
    main()

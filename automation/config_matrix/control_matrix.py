#!/usr/bin/env python3
"""Extend immutable matrix inventories with explicit CtrlNastiKey address widths.

Keep the pinned base and library runners intact while their surveys finish.
Logical profiles record ctrlbits=N; actual compiler commands use the native
--control-address-bits=N option. Host-memory ID reuse composes independently.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import matrix
import extended_matrix

ROOT = Path(__file__).resolve().parents[2]
BASE_SHA256 = 'e358e62af737f997ea5d9486258bdb7fda12eaec49045b2addcf38f76bb5bbd9'
EXTENDED_SHA256 = '76024107086dec494a77e9e5539c5973067fadb88d469feb25704af983b4644f'
LIBRARY_SHA256 = 'e2178ed0e8b1bbf7fece632461f914e148e14ea700737e0c62031ea87964fbba'
VALUES = ['', 'ctrlbits=13', 'ctrlbits=16', 'ctrlbits=32']


def check_runners():
    for name, sha in [('matrix.py', BASE_SHA256), ('extended_matrix.py', EXTENDED_SHA256),
                      ('library_matrix.py', LIBRARY_SHA256)]:
        if matrix.digest(ROOT / 'automation/config_matrix' / name) != sha:
            raise RuntimeError('Review changed matrix runner before use: ' + name)


def inventory(parent, output):
    check_runners()
    data = json.loads(parent.read_text())
    if 'control_address_bits' in data['axes']:
        raise ValueError('Parent already declares the control-address axis')
    data['axes']['control_address_bits'] = VALUES.copy()
    data['parent_inventory'] = {'path': str(parent.resolve()), 'sha256': matrix.digest(parent)}
    data.setdefault('compiler_parameter_axes', {})['control_address_bits'] = {
        'source_key': 'midas.widgets.CtrlNastiKey',
        'source_value': 'up(CtrlNastiKey).copy(addrBits=N)',
        'native_option': '--control-address-bits=N',
        'empty_value': 'Preserve the original platform default; do not auto-enlarge.',
        'scope': 'Explicit finite values; additional numeric constructor values remain unenumerated.'}
    candidates = sum(t['eligibility'] != 'excluded' for t in data['targets'])
    data['planned_rows'] = candidates * len(data['platforms']) * math.prod(
        len(values) for values in data['axes'].values())
    data['runner'] = {'path': str(Path(__file__).resolve()), 'sha256': matrix.digest(__file__),
                      'base_sha256': BASE_SHA256, 'extended_sha256': EXTENDED_SHA256,
                      'library_sha256': LIBRARY_SHA256}
    data['scope'] += ' Explicit compiler control-address-width axis; target configurations unchanged.'
    output.mkdir(parents=True, exist_ok=False)
    matrix.write_json(output / 'inventory.json', data)
    print(json.dumps({'candidates': candidates, 'planned_rows': data['planned_rows']}))


def install_control_parameters():
    check_runners()
    original_execute = matrix.execute

    def execute(command, directory, timeout, env):
        if '--compile-baseline' not in command:
            return original_execute(command, directory, timeout, env)
        command = command.copy()
        position = command.index('--platform-config') + 1
        parts = command[position].split('_')
        values = [p for p in parts if p.startswith('ctrlbits=')]
        if len(values) > 1:
            raise ValueError('Multiple control-width settings in one profile')
        bits = None
        if values:
            value = values[0]
            if value not in VALUES:
                raise ValueError('Undeclared control-address width: ' + value)
            bits = int(value.split('=', 1)[1])
            command[position] = '_'.join(p for p in parts if p != value)
            command.append('--control-address-bits=' + str(bits))
        result = original_execute(command, directory, timeout, env)
        parameters = dict(result.get('compiler_parameter_values', {}))
        if bits is not None:
            parameters['control_address_bits'] = bits
        result['compiler_parameter_values'] = parameters
        result.setdefault('compiler_platform_config', command[position])
        return result

    matrix.execute = execute
    matrix.__file__ = str(Path(__file__).resolve())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'inventory':
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('command', choices=['inventory'])
        parser.add_argument('--parent', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        args = parser.parse_args()
        return inventory(args.parent, args.output)
    check_runners()
    if '--inventory' not in sys.argv:
        raise SystemExit('Supply run --inventory with an immutable inventory')
    data = json.loads(Path(sys.argv[sys.argv.index('--inventory') + 1]).read_text())
    if data.get('library_top_module'):
        import library_matrix
        original_main = matrix.main

        def run_library():
            # Library setup first installs its working-directory and ID-reuse
            # wrappers. Place the control wrapper outside both to retain every
            # parameter in the final execution receipt.
            install_control_parameters()
            return original_main()

        matrix.main = run_library
        return library_matrix.main()
    extended_matrix.install_parameters()
    install_control_parameters()
    return matrix.main()


if __name__ == '__main__':
    raise SystemExit(main())

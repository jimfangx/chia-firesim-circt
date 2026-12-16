#!/usr/bin/env python3
"""Run the configuration crossbar with explicit native compiler parameters.

This companion keeps the existing runner unchanged while pinned surveys finish.
The logical recipe includes the parameter axis; command and
compiler_platform_config record the actual Scala profile, with native options
passed separately. Guest configurations and frontend input identities are kept.

Create the extended inventory with:
  extended_matrix.py inventory --parent path/to/inventory.json --output directory
Then use the same `run` arguments as matrix.py, including e.g.
  --baseline --axis 'host_id_reuse=idbits=4,flight=8'
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys
import matrix

BASE_SHA256 = 'e358e62af737f997ea5d9486258bdb7fda12eaec49045b2addcf38f76bb5bbd9'
BASE_PATH = Path(matrix.__file__).resolve()
VALUES = ['', 'idbits=4,flight=8', 'idbits=0,flight=2', 'idbits=2,flight=7']


def check_base():
    if matrix.digest(BASE_PATH) != BASE_SHA256:
        raise RuntimeError('Base runner changed; review the companion before updating its pinned hash')


def inventory(args):
    check_base()
    manifest = json.loads(args.parent.read_text())
    if 'host_id_reuse' in manifest['axes']:
        raise ValueError('Parent already has a host_id_reuse axis')
    manifest['axes']['host_id_reuse'] = VALUES.copy()
    manifest['parent_inventory'] = {'path': str(args.parent.resolve()),
                                    'sha256': matrix.digest(args.parent)}
    manifest['compiler_parameter_axes'] = {
        'host_id_reuse': {
            'source_key': 'midas.core.HostMemIdSpaceKey',
            'source_value': 'Some(AXI4IdSpaceConstraint(idBits, maxFlight))',
            'native_option': '--host-memory-id-reuse=idBits,maxFlight',
            'empty_value': 'None; preserve the default physical ID-span guard',
            'scope': 'Finite declared values; numeric constructors admit additional choices.'}}
    manifest['runner'] = {'path': str(Path(__file__).resolve()),
                          'sha256': matrix.digest(__file__),
                          'base_path': str(BASE_PATH), 'base_sha256': BASE_SHA256}
    targets = sum(t['eligibility'] != 'excluded' for t in manifest['targets'])
    manifest['planned_rows'] = targets * len(manifest['platforms']) * math.prod(
        len(v) for v in manifest['axes'].values())
    manifest['scope'] += ' Explicit native host-memory ID-reuse axis; other numeric values remain unenumerated.'
    matrix.write_json(args.output / 'inventory.json', manifest)
    print(json.dumps({'targets': targets, 'platforms': len(manifest['platforms']),
                      'planned_rows': manifest['planned_rows']}))


def install_parameters():
    check_base()
    original_execute = matrix.execute

    def execute(command, directory, timeout, env):
        if '--compile-baseline' not in command:
            return original_execute(command, directory, timeout, env)
        command = command.copy()
        position = command.index('--platform-config') + 1
        parts = command[position].split('_')
        values = [p for p in parts if p.startswith('idbits=')]
        if len(values) > 1:
            raise ValueError('Multiple host ID reuse settings in one recipe')
        parameters = {}
        if values:
            value = values[0]
            match = re.fullmatch(r'idbits=(\d+),flight=(\d+)', value)
            if value not in VALUES or match is None:
                raise ValueError('Undeclared host ID reuse setting: ' + value)
            bits, flight = map(int, match.groups())
            command[position] = '_'.join(p for p in parts if p != value)
            command.append(f'--host-memory-id-reuse={bits},{flight}')
            parameters['host_id_reuse'] = {'idBits': bits, 'maxFlight': flight}
        result = original_execute(command, directory, timeout, env)
        result.update(compiler_platform_config=command[position],
                      compiler_parameter_values=parameters,
                      base_runner_sha256=BASE_SHA256)
        return result

    matrix.execute = execute
    # The base runner hashes __file__ when creating invocation/row identities.
    # The companion embeds and verifies the hash of its complete base runner.
    matrix.__file__ = str(Path(__file__).resolve())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'inventory':
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('command', choices=['inventory'])
        parser.add_argument('--parent', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        inventory(parser.parse_args())
        return 0
    install_parameters()
    return matrix.main()


if __name__ == '__main__':
    raise SystemExit(main())

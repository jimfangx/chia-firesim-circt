#!/usr/bin/env python3
"""Bind an unchanged native cell to control metadata from an exact recompile.

GroundTest's original genHeader is intentionally empty. The source host runtime
adds the existing SDK driver explicitly; its address comes from the compiler's
actual control-region table, never a guessed widget ordering or fixed address.
"""
import json
from pathlib import Path
import re
import subprocess

from matrix import digest, write_json

ROOT = Path(__file__).resolve().parents[2]


def bind(candidate, output, snapshot=None):
    candidate, output = Path(candidate).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    row_file = candidate.parent / 'result.json'
    row = json.loads(row_file.read_text())
    assert row['status'] == 'compiled'
    source = Path(row['input_dir'])
    pins = {str(row_file): digest(row_file), str(Path(__file__)): digest(__file__)}
    pins.update({str(source / n): h for n, h in row['inputs'].items()})
    pins.update({str(candidate / n): h for n, h in row['products'].items()})
    compiler = Path(row['command'][0])
    pins[str(compiler)] = row['compiler_sha256']
    assert all(digest(p) == h for p, h in pins.items())
    if snapshot is None:
        snapshot = output / 'snapshot'
        command = row['command'].copy()
        command[command.index('--output-dir') + 1] = str(snapshot)
        if '--emit-debug-snapshots' not in command:
            command.append('--emit-debug-snapshots')
        with (output / 'compile.log').open('w') as log:
            result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        write_json(output / 'compile.json', {'command': command, 'returncode': result.returncode,
                                            'log_sha256': digest(output / 'compile.log')})
        assert result.returncode == 0, 'Control snapshot recompile failed'
    else:
        snapshot = Path(snapshot).resolve()

    def resources(path):
        # Compiler file lists contain directory-specific absolute paths. Compare
        # the complete ordered resource contents, including duplicate entries.
        result = []
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            resource = Path(line.strip())
            if not resource.is_absolute():
                resource = path.parent / resource
            assert resource.is_file(), 'Missing resource: ' + str(resource)
            pins[str(resource)] = digest(resource)
            result.append((resource.name, digest(resource)))
        return result

    products = []
    for name, expected in row['products'].items():
        product = snapshot / name
        pins[str(product)] = digest(product)
        same_bytes = pins[str(product)] == expected
        if name == 'firrtl_black_box_resource_files.f':
            assert resources(candidate / name) == resources(product), 'Resource contents changed'
        else:
            assert same_bytes, 'Snapshot recompile changed functional product: ' + name
        products.append({'name': name, 'same_bytes': same_bytes})
    mlir = snapshot / 'post-fame-control-address-decode.mlir'
    pins[str(mlir)] = digest(mlir)
    tables = re.findall(r'goldengate.controlRegions = (\[[^\n]*?\])', mlir.read_text())
    assert len(tables) == 1, 'Expected one actual native control-region table'
    entries = re.findall(r'\{([^{}]*)\}', tables[0])
    regions = []
    for entry in entries:
        name = re.fullmatch(r'name = "([A-Za-z0-9_]+)", size = (\d+) : i64, '
                            r'slave = (\d+) : i32, start = (\d+) : i64', entry)
        assert name, 'Unrecognized native control region: ' + entry
        n, size, slave, start = name.groups()
        regions.append({'name': n, 'size': int(size), 'slave': int(slave), 'start': int(start)})
    assert regions and len({r['name'] for r in regions}) == len(regions)
    assert [r['slave'] for r in regions] == list(range(len(regions)))
    end = 0
    for region in regions:
        assert region['size'] > 0 and region['size'] % 4 == 0
        assert region['start'] >= end and region['start'] % 4 == 0
        end = region['start'] + region['size']
    ground = [r for r in regions if r['name'].startswith('GroundTestBridgeModule_')]
    assert len(ground) == 1 and ground[0]['size'] == 4, 'Expected one original success register'
    ground = ground[0]
    (output / 'noceval_groundtest.h').write_text(
        '#pragma once\n#include <cstdint>\n'
        f'constexpr uint64_t noceval_groundtest_success_address = {ground["start"]}ULL;\n')
    assert all(digest(p) == h for p, h in pins.items())
    record = {'status': 'passed', 'input_sha256': pins, 'regions': regions,
              'groundtest': ground, 'products': products,
              'generated_header_sha256': digest(output / 'noceval_groundtest.h'),
              'scope': 'Actual compiler control metadata bound to byte-identical native RTL, '
                       'headers and other products; resource paths compared by ordered contents. '
                       'Explicit host factory supplement for the original driverless GroundTest.',
              'full_matrix_complete': False}
    write_json(output / 'verification.json', record)
    return record

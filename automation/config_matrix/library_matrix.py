#!/usr/bin/env python3
"""Run original Rocket Chip library systems through the FireSim compiler matrix.

Uses LibraryRocketHarness instead of Chipyard's DigitalTop. The original
TestHarness working directory resolves its original boot ROM; bridge replacement
preserves memory/MMIO apertures, clocks, interrupt tieoffs and incoming AXI tieoff.
Receipts retain actual commands and the pinned parent runner implementation.
"""
import json
from pathlib import Path
import sys
import matrix
import extended_matrix

ROOT = Path(__file__).resolve().parents[2]
TOP = 'configmatrix.LibraryRocketHarness'


def main():
    if '--inventory' not in sys.argv:
        raise SystemExit('Supply run --inventory with a library-system inventory')
    inventory = Path(sys.argv[sys.argv.index('--inventory') + 1])
    manifest = json.loads(inventory.read_text())
    assert manifest['library_top_module'] == TOP
    for path, digest in manifest['library_source_inputs'].items():
        assert matrix.digest(ROOT / path) == digest, 'Library source changed: ' + path
    assert matrix.digest(ROOT / 'automation/config_matrix/extended_matrix.py') == manifest['extended_runner_sha256']
    extended_matrix.install_parameters()
    original_execute = matrix.execute

    def execute(command, directory, timeout, env):
        if 'chipyard.Generator' not in command:
            return original_execute(command, directory, timeout, env)
        command = command.copy()
        command[command.index('--top-module') + 1] = TOP
        working = ROOT / 'generators/rocket-chip'
        result = original_execute(['/usr/bin/env', '--chdir=' + str(working)] + command,
                                  directory, timeout, env)
        result.update(frontend_top_module=TOP, working_directory=str(working))
        return result

    matrix.execute = execute
    matrix.__file__ = str(Path(__file__).resolve())
    return matrix.main()


if __name__ == '__main__':
    raise SystemExit(main())

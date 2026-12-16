#!/usr/bin/env python3
"""Run original standalone libraries with pinned elaboration-time workloads."""
import json
from pathlib import Path
import sys

import matrix
import unittest_matrix
from freeze_testchip_tables import freeze


def main():
    if '--inventory' not in sys.argv:
        raise SystemExit('Supply run --inventory')
    manifest = json.loads(Path(sys.argv[sys.argv.index('--inventory') + 1]).read_text())
    assert manifest['unit_library_workload_runner_sha256'] == matrix.digest(__file__)
    records = {t['name']: t for t in manifest['targets']}
    execute = matrix.execute

    def original_workload(command, directory, timeout, env):
        result = execute(command, directory, timeout, env)
        if 'chipyard.Generator' not in command or result['returncode']:
            return result
        configs = command[command.index('--configs') + 1].split(',')
        assert len(configs) == 1
        target = records[configs[0]]
        original = target.get('original_workload_fir')
        if original is None:
            return result
        assert matrix.digest(original) == target['original_workload_fir_sha256']
        generated = directory / 'FireSim.fir'
        independent = directory / 'FireSim.independent-random.fir'
        assert not independent.exists()
        generated.rename(independent)
        try:
            receipt = freeze(original, independent, generated)
            proof = directory / 'original-workload-freeze.json'
            matrix.write_json(proof, receipt)
            result.update(original_workload_freeze={'path': str(proof),
                                                    'sha256': matrix.digest(proof)})
        except (ValueError, AssertionError) as error:
            result.update(returncode=1, original_workload_error=str(error))
        return result

    # The existing runner still chooses the original UnitTestSuite wrapper and
    # enforces its source/control pins. Its normal resource snapshot and input
    # hashing occur after this strictly checked workload preservation step.
    matrix.execute = original_workload
    return unittest_matrix.run()


if __name__ == '__main__':
    main()

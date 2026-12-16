#!/usr/bin/env python3
"""Run standalone unit matrices with opt-in, source-preserving observers."""
import json
from pathlib import Path
import shutil
import sys

import matrix
import unittest_matrix
from freeze_testchip_tables import freeze
from hardware_fidelity import compare
from unit_test_observers import instrument


def main():
    if '--inventory' not in sys.argv:
        raise SystemExit('Supply run --inventory')
    manifest = json.loads(Path(sys.argv[sys.argv.index('--inventory') + 1]).read_text())
    assert manifest['unit_observer_runner_sha256'] == matrix.digest(__file__)
    classifier = manifest['unit_observer_import_compiler']
    assert matrix.digest(classifier['path']) == classifier['sha256']
    records = {t['name']: t for t in manifest['targets']}
    execute = matrix.execute
    snapshot = matrix.snapshot_blackboxes

    def observed_source(command, directory, timeout, env):
        result = execute(command, directory, timeout, env)
        if 'chipyard.Generator' not in command or result['returncode']:
            return result
        configs = command[command.index('--configs') + 1].split(',')
        assert len(configs) == 1
        target = records[configs[0]]
        try:
            if original := target.get('original_workload_fir'):
                assert matrix.digest(original) == target['original_workload_fir_sha256']
                generated = directory / 'FireSim.fir'
                independent = directory / 'FireSim.independent-random.fir'
                frozen = directory / 'FireSim.original-workload.fir'
                assert not independent.exists() and not frozen.exists()
                generated.rename(independent)
                workload = freeze(original, independent, frozen)
                proof = directory / 'original-workload-freeze.json'
                matrix.write_json(proof, workload)
                shutil.copyfile(frozen, generated)
                result['original_workload_freeze'] = {'path': str(proof),
                                                      'sha256': matrix.digest(proof)}
            original = target['original_harness_fir']
            assert matrix.digest(original) == target['original_harness_fir_sha256']
            fidelity = compare(original, directory / 'FireSim.fir', 'TestHarness')
            if fidelity['status'] != 'passed':
                raise ValueError('Original whole-harness fidelity differs: ' +
                                 repr(fidelity['changed_definitions']))
            proof = directory / 'original-harness-fidelity.json'
            matrix.write_json(proof, fidelity)
            result['original_harness_fidelity'] = {'path': str(proof),
                                                   'sha256': matrix.digest(proof)}
            # Observe only after preserving the original randomized workload.
            # The importer receives immutable copies of these executed inputs.
            observer = instrument(directory, classifier['path'])
            for name in ['FireSim.fir', 'FireSim.anno.json']:
                shutil.copyfile(directory / name, directory / name.replace('FireSim.', 'FireSim.observed.'))
            proof = directory / 'observer-receipt.json'
            matrix.write_json(proof, observer)
            result['source_observers'] = {'path': str(proof), 'sha256': matrix.digest(proof)}
        except (ValueError, AssertionError) as error:
            result.update(returncode=1, source_observer_error=str(error))
        return result

    def snapshot_observed_source(directory):
        products, resources = snapshot(directory)
        # Pin the actual executed pre-observer input and every adapter stage;
        # native rows cannot silently reuse a different workload or selection.
        stages = ['FireSim.independent-random.fir', 'FireSim.original-workload.fir',
                  'original-workload-freeze.json', 'FireSim.observed.fir',
                  'original-harness-fidelity.json',
                  'FireSim.observed.anno.json', 'observer-receipt.json',
                  'observer-source-import-input/FireSim.fir',
                  'observer-source-import-input/FireSim.anno.json',
                  'observer-source-import/input.mlir',
                  'observer-source-import/analysis.json', 'observer-source-import.log']
        for name in stages:
            path = directory / name
            if path.is_file():
                products[name] = matrix.digest(path)
        return products, resources

    matrix.execute = observed_source
    matrix.snapshot_blackboxes = snapshot_observed_source
    return unittest_matrix.run()


if __name__ == '__main__':
    main()

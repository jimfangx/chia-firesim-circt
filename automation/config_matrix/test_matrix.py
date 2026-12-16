import json
from pathlib import Path
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

import matrix
import report


class SchedulingTest(unittest.TestCase):
    def test_other_target_proceeds_while_first_target_waits(self):
        cache = matrix.SharedInputCache()
        entered, release = threading.Event(), threading.Event()
        calls = []

        def slow():
            calls.append('slow')
            entered.set()
            if not release.wait(5):
                raise TimeoutError('test did not release elaboration')
            return 'first input'

        with ThreadPoolExecutor(max_workers=3) as pool:
            first = pool.submit(cache.get, 'first', slow)
            try:
                self.assertTrue(entered.wait(2))
                second = pool.submit(cache.get, 'second', lambda: 'cached input')
                self.assertEqual(second.result(timeout=2), 'cached input')
                same = pool.submit(cache.get, 'first', slow)
            finally:
                release.set()
            self.assertEqual(first.result(timeout=2), 'first input')
            self.assertEqual(same.result(timeout=2), 'first input')
        self.assertEqual(calls, ['slow'])

    def test_same_target_failure_is_shared(self):
        cache = matrix.SharedInputCache()
        calls = []

        def fail():
            calls.append('called')
            raise ValueError('broken input')

        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = [pool.submit(cache.get, 'target', fail) for _ in range(3)]
            for future in futures:
                with self.assertRaisesRegex(ValueError, 'broken input'):
                    future.result(timeout=2)
        self.assertEqual(calls, ['called'])

    def test_rows_overlap_and_submission_stays_bounded(self):
        jobs, count = 4, 40
        lock, gate = threading.Lock(), threading.Event()
        started = completed = produced = 0

        def rows():
            nonlocal produced
            for i in range(count):
                with lock:
                    produced += 1
                    self.assertLessEqual(produced - completed, jobs)
                yield i

        def work(i):
            nonlocal started, completed
            with lock:
                started += 1
                if started == jobs:
                    gate.set()
            if not gate.wait(5):
                raise TimeoutError('rows were serialized')
            with lock:
                completed += 1
            return i

        self.assertEqual(sorted(matrix.bounded_results(work, rows(), jobs)), list(range(count)))


class PublicationPolicyTest(unittest.TestCase):
    def fixture(self, directory, platform='u250'):
        for name in matrix.publication.output_names('FireSim-generated', platform):
            if name == 'post-bridge-extraction.json':
                name = 'post-bridge-extraction-all.json'
            (directory / name).write_text('[]' if name.endswith('.json') else 'fixture\n')

    def test_f2_requires_protocol_but_u250_does_not(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            self.fixture(path)
            self.assertIsNone(matrix.complete_files(path, 'u250')[1])
            self.assertIn('f2-cpu-stream-protocol', matrix.complete_files(path, 'f2')[1])
            (path / 'FireSim-generated.f2-cpu-stream-protocol.json').write_text('{}')
            self.assertIsNone(matrix.complete_files(path, 'f2')[1])

    def test_zero_exit_cannot_mask_missing_or_invalid_collateral(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            self.fixture(path)
            collateral = path / 'FireSim-generated.memory-origins.json'
            for value in ('', 'null', '12', '{broken'):
                collateral.write_text(value)
                self.assertIsNotNone(matrix.complete_files(path, 'u250')[1], value)
            collateral.unlink()
            self.assertIsNotNone(matrix.complete_files(path, 'u250')[1])

    def test_empty_optional_body_and_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            self.fixture(path)
            (path / 'FireSim-generated.peer2peer.const.yaml').write_text('')
            before, error = matrix.complete_files(path, 'u250')
            self.assertIsNone(error)
            (path / 'FireSim-generated.sv').write_text('changed RTL')
            after, error = matrix.complete_files(path, 'u250')
            self.assertIsNone(error)
            self.assertNotEqual(before, after)
            (path / 'FireSim-generated.sv').write_text('')
            self.assertIn('Empty', matrix.complete_files(path, 'u250')[1])

    def test_symlink_cannot_supply_an_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            self.fixture(path)
            rtl = path / 'FireSim-generated.sv'
            rtl.rename(path / 'other.sv')
            rtl.symlink_to(path / 'other.sv')
            self.assertIn('Missing', matrix.complete_files(path, 'u250')[1])

    def test_report_rejects_other_wrappers_and_modified_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = {'name': 'chipyard.TestConfig', 'configs': ['MinimalTweaks', 'chipyard.TestConfig']}
            manifest = {'frontend_sha256': 'frontend', 'sources': {'source.scala': 'source'}}
            source = root / matrix.input_identity(manifest, target)
            source.mkdir()
            (source / 'FireSim.fir').write_text('real input fixture')
            inputs = {'FireSim.fir': matrix.digest(source / 'FireSim.fir')}
            (source / 'result.json').write_text(json.dumps({'target': target['name'],
                                                         'configs': target['configs'], 'products': inputs}))
            row_dir = root / 'row'
            candidate = row_dir / 'candidate'
            candidate.mkdir(parents=True)
            self.fixture(candidate)
            products, error = matrix.complete_files(candidate, 'u250')
            row = {'input_schema': matrix.INPUT_SCHEMA,
                   'frontend_sha256': 'frontend', 'input_dir': str(source), 'inputs': inputs,
                   'platform': 'u250', 'status': 'compiled', 'products': products,
                   '_receipt': str(row_dir / 'result.json')}
            self.assertEqual(report.assess(row, target, manifest), ('compiled', None))
            other = dict(target, configs=['ClockAndMemoryOverride', target['name']])
            self.assertIsNone(report.assess(row, other, manifest)[0])
            (source / 'FireSim.fir').write_text('modified input fixture')
            self.assertEqual(report.assess(row, target, manifest)[0], 'invalid_evidence')

    def test_external_rtl_is_frozen_and_original_annotation_retained(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shared = root / 'vendor.sv'
            shared.write_text('module vendor; endmodule\n')
            source = root / 'inputs'
            source.mkdir()
            raw = [{'class': 'firrtl.transforms.BlackBoxPathAnno', 'path': str(shared)}]
            anno = source / 'FireSim.anno.json'
            anno.write_text(json.dumps(raw))
            firrtl = source / 'FireSim.fir'
            body = '\n  module Test:\n    skip\n'
            firrtl.write_text('FIRRTL version 3.3.0\ncircuit Test :%[' + json.dumps(raw) + ']' + body)
            products, resources = matrix.snapshot_blackboxes(source)
            self.assertEqual(json.loads((source / 'FireSim.frontend.anno.json').read_text()), raw)
            frozen = Path(json.loads(anno.read_text())[0]['path'])
            text = firrtl.read_text()
            embedded, end = json.JSONDecoder().raw_decode(text, text.index('%[') + 2)
            self.assertEqual(embedded, json.loads(anno.read_text()))
            self.assertEqual(text[end:], ']' + body)
            self.assertIn('FireSim.frontend.fir', products)
            self.assertEqual(frozen.read_bytes(), shared.read_bytes())
            shared.write_text('changed by a later frontend\n')
            self.assertNotEqual(matrix.digest(shared), matrix.digest(frozen))
            self.assertEqual(products[resources[0]['snapshot']], matrix.digest(frozen))
            shared.unlink()
            self.assertTrue(frozen.is_file())

    def test_output_resources_are_bound_and_cannot_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / 'candidate'
            output.mkdir()
            self.fixture(output)
            resource = output / 'helper.v'
            resource.write_text('module helper; endmodule\n')
            listing = output / 'firrtl_black_box_resource_files.f'
            listing.write_text(str(resource) + '\n')
            before, error = matrix.complete_files(output, 'u250')
            self.assertIsNone(error)
            self.assertIn(resource.name, before)
            self.assertIn(listing.name, before)
            resource.write_text('changed resource\n')
            self.assertNotEqual(before, matrix.complete_files(output, 'u250')[0])
            resource.unlink()
            self.assertIn('Missing', matrix.complete_files(output, 'u250')[1])
            external = root / 'external.v'
            external.write_text('outside candidate\n')
            listing.write_text(str(external) + '\n')
            self.assertIn('escapes candidate', matrix.complete_files(output, 'u250')[1])
            listing.write_text(str(resource) + '\n')
            resource.symlink_to(external)
            self.assertIn('escapes candidate', matrix.complete_files(output, 'u250')[1])

    def test_report_does_not_credit_legacy_unbound_resources(self):
        self.assertIsNone(report.assess({}, {}, {})[0])

    def test_adaptation_rejects_unobserved_chips_but_allows_empty_top(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            annotations = source / 'FireSim.frontend.anno.json'
            infrastructure = [dict(**{'class': 'firesim.lib.bridgeutils.BridgeAnnotation'},
                                   widgetClass='midas.widgets.' + name + 'BridgeModule')
                              for name in ['PeekPoke', 'ResetPulse', 'Clock']]
            annotations.write_text(json.dumps(infrastructure))
            firrtl = source / 'FireSim.fir'
            firrtl.write_text('circuit FireSim :\n  module DigitalTop_1 :\n    skip\n')
            self.assertIn('did not expose the DUT', matrix.adaptation_error(source))
            firrtl.write_text('circuit FireSim :\n  module EmptyChipTop :\n    skip\n')
            self.assertIsNone(matrix.adaptation_error(source))
            firrtl.write_text('circuit FireSim :\n  module ChipTop :\n    skip\n')
            annotations.write_text(json.dumps(infrastructure + [
                {'class': 'firesim.lib.bridgeutils.BridgeAnnotation',
                 'widgetClass': 'firechip.goldengateimplementations.TracerVBridgeModule'}]))
            self.assertIsNone(matrix.adaptation_error(source))

    def test_report_does_not_credit_compiled_unadapted_dut(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = {'name': 'chipyard.MultiChipConfig', 'configs': ['MultiChipConfig']}
            manifest = {'frontend_sha256': 'frontend', 'sources': {}}
            source = root / matrix.input_identity(manifest, target)
            source.mkdir()
            (source / 'FireSim.fir').write_text('circuit FireSim :\n  module DigitalTop :\n    skip\n')
            (source / 'FireSim.frontend.anno.json').write_text('[]')
            inputs = {p.name: matrix.digest(p) for p in source.iterdir()}
            (source / 'result.json').write_text(json.dumps(
                {'target': target['name'], 'configs': target['configs'], 'products': inputs}))
            row = {'input_schema': matrix.INPUT_SCHEMA, 'frontend_sha256': 'frontend',
                   'input_dir': str(source), 'inputs': inputs, 'status': 'compiled'}
            self.assertEqual(report.assess(row, target, manifest)[0], 'adaptation_failed')


if __name__ == '__main__':
    unittest.main()

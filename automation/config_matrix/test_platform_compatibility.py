import copy
import json
from pathlib import Path
import tempfile
import unittest

import matrix
import platform_compatibility as compatibility


class PlatformCompatibilityTest(unittest.TestCase):
    def fir(self, connected=True):
        return ('FIRRTL version 3.3.0\ncircuit FireSim :\n'
                '  extmodule RenamedEndpoint :\n    input clock : Clock\n'
                '  module Core :\n' + ('    inst link of RenamedEndpoint\n' if connected else '') +
                '  module FireSim :\n    inst dut of Core\n')

    def annotations(self):
        return [{'class': 'firesim.lib.bridgeutils.BridgeAnnotation',
                 'target': '~FireSim|RenamedEndpoint', 'widgetClass': compatibility.NIC}]

    def evidence(self, connected=True):
        return {'target': 'chipyard.NeutralNameConfig', 'input_dir': '/frozen/input', 'products': {'FireSim.fir': 'fir-hash'},
                'incoming_nic_bridges': compatibility.incoming_nic_bridges(self.fir(connected), self.annotations())}

    def manifest(self):
        return {'frontend_sha256': 'frontend-hash', 'platforms': {'vitis': 'BaseVitisConfig'}, 'axes': {'memory': ['', 'FCFS16GBQuadRank'],
                 'nic_mode': ['normal', 'loopback']}}

    def cell(self, platform='vitis', mode='normal', memory=''):
        profile = (memory + '_' if memory else '') + 'BaseVitisConfig'
        return {'target': 'chipyard.NeutralNameConfig', 'platform': platform,
                'settings': {'memory': memory, 'nic_mode': mode}, 'inputs': {'FireSim.fir': 'fir-hash'},
                'frontend_sha256': 'frontend-hash', 'input_schema': matrix.INPUT_SCHEMA,
                'input_dir': '/frozen/input', 'profile': profile,
                'command': ['native', '/frozen/input/FireSim.fir', '--annotation-file', '/frozen/input/FireSim.anno.json', '--platform-config', profile],
                'status': 'compile_failed'}

    def test_exact_reachable_widget_independent_of_target_name(self):
        proof = self.evidence()
        self.assertEqual(proof['incoming_nic_bridges'][0]['instance_path'], [
            {'parent': 'FireSim', 'instance': 'dut', 'module': 'Core'},
            {'parent': 'Core', 'instance': 'link', 'module': 'RenamedEndpoint'}])
        for mode in ['normal', 'loopback']:
            for memory in ['', 'FCFS16GBQuadRank']:
                result = compatibility.classify_cell(self.cell(mode=mode, memory=memory), self.manifest(), proof)
                self.assertEqual(result['decision'], 'source_platform_unsupported')
                self.assertFalse(result['inconsistent_native_acceptance'])

    def test_other_platforms_are_never_excluded(self):
        for platform in ['u200', 'u250', 'u280', 'vcu118', 'f2', 'f1', 'corigin', 'nitefury', 'v80']:
            self.assertIsNone(compatibility.classify_cell(self.cell(platform), self.manifest(), self.evidence()))

    def test_dead_bridge_name_only_and_unknown_implementation_remain_gaps(self):
        self.assertIsNone(compatibility.classify_cell(self.cell(), self.manifest(), self.evidence(False)))
        for field, value in [('widgetClass', 'Other.SimpleNICBridgeModule'),
                              ('target', '~Other|RenamedEndpoint'),
                              ('widgetConstructorKey', {'unreviewed': True}),
                              ('class', 'Other.BridgeAnnotation')]:
            annotations = self.annotations()
            annotations[0][field] = value
            self.assertEqual(compatibility.incoming_nic_bridges(self.fir(), annotations), [])

    def test_inconsistent_native_success_is_not_credited(self):
        row = self.cell()
        row['status'] = 'compiled'
        result = compatibility.classify_cell(row, self.manifest(), self.evidence())
        self.assertEqual(result['decision'], 'source_platform_unsupported')
        self.assertTrue(result['inconsistent_native_acceptance'])

    def test_unrecognized_options_and_modified_provenance_reject(self):
        for field, value in [('frontend_sha256', 'another-frontend'), ('inputs', {}),
                              ('profile', 'WithAnotherEngine_BaseVitisConfig'),
                              ('input_schema', 'another-schema')]:
            row = self.cell()
            row[field] = value
            with self.assertRaisesRegex(ValueError, 'provenance mismatch'):
                compatibility.classify_cell(row, self.manifest(), self.evidence())
        row = self.cell()
        row['settings']['unknown_axis'] = 'WithAnotherEngine'
        with self.assertRaisesRegex(ValueError, 'option axes'):
            compatibility.classify_cell(row, self.manifest(), self.evidence())

    def test_new_manifest_axis_and_overridden_engine_never_inherit_source_proof(self):
        manifest, row = self.manifest(), self.cell()
        manifest['axes']['engine'] = ['WithIncomingStreamSupport']
        row['settings']['engine'] = 'WithIncomingStreamSupport'
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            compatibility.classify_cell(row, manifest, self.evidence())
        manifest = self.manifest()
        manifest['platforms']['vitis'] = 'DifferentVitisConfig'
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            compatibility.classify_cell(self.cell(), manifest, self.evidence())

    def test_native_command_cannot_select_different_inputs_or_second_profile(self):
        for mode in ['fir', 'annotation', 'duplicate-profile', 'truncated-option']:
            row = self.cell()
            if mode == 'fir':
                row['command'][1] = '/other/FireSim.fir'
            elif mode == 'annotation':
                row['command'][3] = '/other/FireSim.anno.json'
            elif mode == 'duplicate-profile':
                row['command'] += ['--platform-config', 'OtherConfig']
            else:
                row['command'] = row['command'][:-1]
            with self.assertRaisesRegex(ValueError, 'provenance mismatch'):
                compatibility.classify_cell(row, self.manifest(), self.evidence())

    def test_duplicate_annotations_and_unresolved_instances_reject(self):
        with self.assertRaisesRegex(ValueError, 'duplicate SimpleNIC'):
            compatibility.incoming_nic_bridges(self.fir(), self.annotations() * 2)
        with self.assertRaisesRegex(ValueError, 'Unresolved FIRRTL instance'):
            compatibility.incoming_nic_bridges(self.fir() + '    inst bad of Missing\n', self.annotations())

    def fixture(self, root):
        manifest = self.manifest()
        manifest.update(frontend='/frozen/frontend.jar', sources={'Config.scala': 'config-hash'},
                        targets=[{'name': 'chipyard.NeutralNameConfig', 'configs': ['Adapters', 'Original']}])
        target = manifest['targets'][0]
        directory = root / matrix.input_identity(manifest, target)
        directory.mkdir()
        annotations = self.annotations()
        fir = self.fir().replace('circuit FireSim :', 'circuit FireSim :%[' + json.dumps(annotations) + ']')
        (directory / 'FireSim.fir').write_text(fir)
        for name in ['FireSim.anno.json', 'FireSim.frontend.anno.json']:
            (directory / name).write_text(json.dumps(annotations))
        receipt = {'status': 'elaborated', 'target': target['name'], 'configs': target['configs'],
                   'input_schema': matrix.INPUT_SCHEMA, 'command': ['java', '-cp', manifest['frontend']],
                   'products': {p.name: matrix.digest(p) for p in directory.iterdir()}}
        matrix.write_json(directory / 'result.json', receipt)
        return manifest, directory, receipt

    def test_verified_input_and_historical_source_separation(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest, directory, receipt = self.fixture(Path(temp))
            proof = compatibility.verified_input(directory, manifest)
            self.assertEqual(proof['target'], 'chipyard.NeutralNameConfig')
            for field, value in [('sources', {'Config.scala': 'old-config'}),
                                  ('frontend_sha256', 'old-frontend')]:
                other = copy.deepcopy(manifest)
                other[field] = value
                self.assertIsNone(compatibility.verified_input(directory, other))

    def test_modified_products_and_rehashed_sidecar_disagreement_reject(self):
        for rehash in [False, True]:
            with tempfile.TemporaryDirectory() as temp:
                manifest, directory, receipt = self.fixture(Path(temp))
                sidecar = directory / 'FireSim.anno.json'
                sidecar.write_text('[]')
                if rehash:
                    receipt['products'][sidecar.name] = matrix.digest(sidecar)
                    matrix.write_json(directory / 'result.json', receipt)
                with self.assertRaisesRegex(ValueError, 'annotation mismatch' if rehash else 'product changed'):
                    compatibility.verified_input(directory, manifest)

    def test_frontend_command_mismatch_rejects(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest, directory, receipt = self.fixture(Path(temp))
            receipt['command'][-1] = '/other.jar'
            matrix.write_json(directory / 'result.json', receipt)
            with self.assertRaisesRegex(ValueError, 'Frontend command mismatch'):
                compatibility.verified_input(directory, manifest)

    def test_reviewed_live_sources_match(self):
        compatibility.reviewed_sources(matrix.ROOT)


if __name__ == '__main__':
    unittest.main()

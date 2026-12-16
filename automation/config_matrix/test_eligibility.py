import copy
import json
from pathlib import Path
import tempfile
import unittest

import eligibility
import matrix


class HardwareEligibilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resources = eligibility.reviewed_resources(matrix.ROOT)

    def annotations(self, module='RenamedPop'):
        return [{'class': 'firrtl.transforms.BlackBoxInlineAnno', 'target': 'FireSim.' + module,
                 'name': name, 'text': text} for name, text in self.resources.items()]

    def fir(self, connected=True, defname='DebugROBPopTrace'):
        return ('FIRRTL version 3.3.0\ncircuit FireSim :\n'
                '  extmodule RenamedPop :\n'
                '    input clock : Clock\n'
                '    defname = ' + defname + '\n'
                '  module Core :\n'
                + ('    inst trace of RenamedPop\n' if connected else '')
                + '  module FireSim :\n    inst dut of Core\n')

    def test_exact_resources_on_reachable_renamed_external(self):
        result = eligibility.hardware_audit(self.fir(), self.annotations(), self.resources)
        self.assertEqual(result['decision'], 'excluded')
        self.assertEqual(result['matched_external_modules'][0]['instance_path'], [
            {'parent': 'FireSim', 'instance': 'dut', 'module': 'Core'},
            {'parent': 'Core', 'instance': 'trace', 'module': 'RenamedPop'}])

    def test_dead_external_declaration_never_excludes(self):
        result = eligibility.hardware_audit(self.fir(False), self.annotations(), self.resources)
        self.assertEqual(result['decision'], 'not_proven_ineligible')

    def test_name_only_and_unrecognized_implementation_never_exclude(self):
        for annotations, defname in [(self.annotations()[:1], 'DebugROBPopTrace'),
                                      ([], 'DebugROBPopTrace'),
                                      (self.annotations(), 'HardDebugROB')]:
            result = eligibility.hardware_audit(self.fir(defname=defname), annotations, self.resources)
            self.assertEqual(result['decision'], 'not_proven_ineligible')

    def test_changed_resource_and_conflicting_global_filename_never_exclude(self):
        for mutation in ('bound', 'other'):
            annotations = self.annotations()
            changed = dict(annotations[0], text=annotations[0]['text'] + '\n// changed implementation')
            if mutation == 'bound':
                annotations[0] = changed
            else:
                annotations.append(dict(changed, target='FireSim.Other'))
            result = eligibility.hardware_audit(self.fir(), annotations, self.resources)
            self.assertEqual(result['decision'], 'not_proven_ineligible')
            self.assertTrue(result['conflicting_resource_names'])

    def test_unresolved_instance_cannot_supply_a_partial_reachability_proof(self):
        fir = self.fir() + '    inst unknown of MissingModule\n'
        with self.assertRaisesRegex(ValueError, 'Unresolved FIRRTL instance'):
            eligibility.hardware_audit(fir, self.annotations(), self.resources)

    def fixture(self, root):
        target = {'name': 'chipyard.UnrelatedNameConfig', 'configs': ['Adapters', 'OriginalConfig']}
        manifest = {'frontend': '/frozen/frontend.jar', 'frontend_sha256': 'frontend-sha',
                    'sources': {'Config.scala': 'source-sha'}, 'targets': [target]}
        directory = root / matrix.input_identity(manifest, target)
        directory.mkdir()
        annotations = self.annotations()
        fir = self.fir().replace('circuit FireSim :',
                                'circuit FireSim :%[' + json.dumps(annotations) + ']')
        (directory / 'FireSim.fir').write_text(fir)
        for name in ('FireSim.anno.json', 'FireSim.frontend.anno.json'):
            (directory / name).write_text(json.dumps(annotations))
        result = {'target': target['name'], 'configs': target['configs'], 'status': 'elaborated',
                  'input_schema': matrix.INPUT_SCHEMA,
                  'command': ['java', '-cp', manifest['frontend'], 'chipyard.Generator'],
                  'products': {p.name: matrix.digest(p) for p in directory.iterdir()}}
        matrix.write_json(directory / 'result.json', result)
        return directory, manifest, result

    def test_current_input_proof_is_independent_of_target_name(self):
        with tempfile.TemporaryDirectory() as temp:
            directory, manifest, result = self.fixture(Path(temp))
            evidence = eligibility.audit_input(directory, manifest, self.resources)
            self.assertEqual(evidence['decision'], 'excluded')
            self.assertEqual(evidence['target'], 'chipyard.UnrelatedNameConfig')

    def test_modified_product_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory, manifest, result = self.fixture(Path(temp))
            with (directory / 'FireSim.fir').open('a') as stream:
                stream.write('\n')
            with self.assertRaisesRegex(ValueError, 'Elaboration product changed'):
                eligibility.audit_input(directory, manifest, self.resources)

    def test_historical_frontend_sources_and_compositions_are_not_current_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            directory, manifest, result = self.fixture(Path(temp))
            for change in ('frontend_sha256', 'sources', 'configs'):
                other = copy.deepcopy(manifest)
                if change == 'configs':
                    other['targets'][0]['configs'].insert(0, 'WithNoDebugROB')
                else:
                    other[change] = 'other' if change == 'frontend_sha256' else {'Config.scala': 'other'}
                self.assertIsNone(eligibility.audit_input(directory, other, self.resources))

    def test_rehashed_sidecar_disagreement_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory, manifest, result = self.fixture(Path(temp))
            sidecar = directory / 'FireSim.anno.json'
            sidecar.write_text('[]')
            result['products'][sidecar.name] = matrix.digest(sidecar)
            matrix.write_json(directory / 'result.json', result)
            with self.assertRaisesRegex(ValueError, 'Embedded/sidecar annotation mismatch'):
                eligibility.audit_input(directory, manifest, self.resources)

    def test_frontend_command_cannot_claim_another_jar(self):
        with tempfile.TemporaryDirectory() as temp:
            directory, manifest, result = self.fixture(Path(temp))
            result['command'][2] = '/other.jar'
            matrix.write_json(directory / 'result.json', result)
            with self.assertRaisesRegex(ValueError, 'frontend command mismatch'):
                eligibility.audit_input(directory, manifest, self.resources)


if __name__ == '__main__':
    unittest.main()

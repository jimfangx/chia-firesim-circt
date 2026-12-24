from pathlib import Path
import hashlib, json, re

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler = json.loads((out / 'compiler.json').read_text())
assert digest(compiler['path']) == compiler['sha256']
production = json.loads((out / 'native-results.json').read_text())
features_path = root / '.local/config-matrix/control-width-feature-composition-v2-20261122/native-results.json'
features = json.loads(features_path.read_text())
assert production['all_invocations_finished'] and features['all_invocations_finished']
assert len(production['cases']) == 17 and len(features['cases']) == 4
assert production['compiler'] == features['compiler'] == compiler
seen, feature_proofs = set(), []
for case in production['cases'] + features['cases']:
    assert case['status'] == 'compiled' and case['sdk_returncode'] == 0
    assert case['original_bridge_constructors_retained'] and case['memory_origins_bound_to_rtl']
    assert all(digest(p) == h for p, h in case['input_sha256'].items())
    assert all(digest(p) == h for p, h in case['sdk_input_sha256'].items())
    directory = Path(case['command'][case['command'].index('--output-dir') + 1])
    assert all(digest(directory / p) == h for p, h in case['products'].items())
    key = (case['target'], case['platform'], case['profile'], case['bits'])
    assert key not in seen
    seen.add(key)
    if 'FeatureChecks' in case['target']:
        rtl = (directory / 'FireSim-generated.sv').read_text()
        header = (directory / 'FireSim-generated.const.h').read_text()
        assert re.search(r'^module GGAssertionBridgeHost\(', rtl, re.M)
        assert 'new synthesized_assertions_t(' in header
        assert re.search(r'^module GGPrintBridgeHost\(', rtl, re.M)
        assert 'synthesized_prints_t' in header
        if 'WithAutoCounterPrintf' in case['profile']:
            assert '[AutoCounter]' in header
        else:
            assert re.search(r'^module GGAutoCounterBridgeHost\(', rtl, re.M)
            assert 'new autocounter_t(' in header
        feature_proofs.append({'name': case['name'], 'platform': case['platform'],
                               'address_bits': case['bits'], 'actual_counter_assertion_print_hardware': True})
oracle = root / '.local/config-matrix/control-address-width-20261122'
parameter = json.loads((oracle / 'parameters-verification.json').read_text())
pins = json.loads((oracle / 'source-reference/pin-verification.json').read_text())
regression_path = root / '.local/config-matrix/control-address-width-v4-20261122/regression-verification.json'
regression = json.loads(regression_path.read_text())
assert pins['status'] == regression['status'] == 'passed'
assert regression['passed_component_tests'] == 15
assert all(digest(p) == h for p, h in regression['input_sha256'].items())
build = json.loads((root / '.local/config-matrix/control-address-width-v4-20261122/build-result.json').read_text())
assert build['returncode'] == 0 and build['inputs_unchanged'] and build['protected_preserved']
assert all(digest(p) == h for p, h in build['source_sha256'].items())
assert all(digest(p) == h for p, h in build['protected_sha256'].items())
controls = [c for c in production['cases'] if c.get('default_products')]
assert len(controls) == 2
assert all(v in ('identical', 'output_path_only') for c in controls for v in c['default_products'].values())
assert len(feature_proofs) == 6
evidence = [out / 'native-results.json', features_path, out / 'cli-negatives.json',
            oracle / 'parameters-verification.json', oracle / 'source-reference/pin-verification.json',
            oracle / 'source-reference/generation.json', regression_path,
            root / '.local/config-matrix/control-address-width-v4-20261122/build-result.json', Path(__file__)]
record = {'status': 'passed', 'compiler': compiler, 'unique_compile_and_sdk_cells': len(seen),
          'rocc_control13_platforms': sorted(c['platform'] for c in production['cases'] if c['name'].startswith('rocc-')),
          'actual_instrumented_feature_cells': feature_proofs,
          'component_tests': 15,
          'source_native_vitis_pin_comparisons': sum(c['proof']['pinComparisons'] for c in pins['cases']),
          'source_native_vitis_atomic_negatives': sum(c['proof']['atomicNegatives'] for c in pins['cases']),
          'default_product_comparison': {c['name']: c['default_products'] for c in controls},
          'protected_inputs_preserved': True,
          'evidence_sha256': {str(p): digest(p) for p in evidence},
          'scope': 'Explicit source CtrlNastiKey address-width support: RoCC13 on all ten platforms; Rocket Vitis13/16/32; six genuinely instrumented feature compositions across Vitis/F2/corigin; two default-output identity controls. Vendor internal CDC behavior is opaque. Original Vitis12 default and its legitimate capacity rejection remain unchanged. Wider64-clone runs, multichannel parameter compositions, other targets/options, and full requested matrix remain pending.',
          'full_matrix_complete': False}
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print('Control width:', len(seen), 'unique compile+SDK cells;', len(feature_proofs), 'real feature cells; default products preserved', flush=True)

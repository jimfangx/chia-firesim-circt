from pathlib import Path
import collections, hashlib, json
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda name: json.loads((out / name).read_text())
build = load('build-result.json')
assert build['returncode'] == 0 and build['inputs_unchanged'] and build['protected_preserved']
assert all(digest(p) == h for p, h in build['source_sha256'].items())
assert all(digest(p) == h for p, h in build['protected_sha256'].items())
assert load('unit-result.json')['returncode'] == load('ctest.json')['returncode'] == 0
source_rtl = load('source-rtl-v2/verification.json')
fame = load('fame-probe/rtl-verification.json')
assert source_rtl['status'] == fame['status'] == 'passed'
assert source_rtl['source_unchanged'] and fame['source_unchanged']
assert fame['bad-gate_returncode'] != 0 and fame['coverage']['actual_target_edges'] == 6000
integration = load('integration-results.json')
regressions = load('regression-results.json')
assert integration['all_invocations_finished'] and len(integration['cases']) == 6
assert all(c['status'] == 'compiled' and c['sdk_returncode'] == 0 for c in integration['cases'])
assert regressions['all_invocations_finished'] and len(regressions['cases']) == 4
assert all(c['passed'] for c in regressions['cases'])
assert integration['compiler'] == regressions['compiler'] == load('compiler.json')
assert digest(integration['compiler']['path']) == integration['compiler']['sha256']
for case in integration['cases']:
    for p, h in case['sdk_input_sha256'].items(): assert digest(p) == h
    directory = Path(case['command'][case['command'].index('--output-dir') + 1])
    for p, h in case['products'].items(): assert digest(directory / p) == h
    if 'WithSynthAsserts' in case['profile']: assert case['synthesized_assertions_retained'] == 4989
for case in regressions['cases']:
    directory = Path(case['command'][case['command'].index('--output-dir') + 1])
    assert all(digest(directory / p) == h for p, h in case['products'].items())
    assert all(digest(p) == h for p, h in case['input_sha256'].items())
snapshot = load('source-snapshot/manifest.json')
assert all(digest(root / p) == h == digest(out / 'source-snapshot' / p) for p, h in snapshot['sha256'].items())
evidence = ['build-result.json', 'compiler.json', 'unit-result.json', 'ctest.json',
            'static-verification.json', 'source-rtl-v2/verification.json',
            'fame-probe/emit-result.json', 'fame-probe/rtl-verification.json',
            'integration-results.json', 'regression-results.json', 'source-snapshot/manifest.json']
record = {'status': 'passed', 'compiler': integration['compiler'],
          'scope': 'Exact original 64-bit Rocket RoCC blackbox source/signature: inline-source dependency contracts, conservative mismatch handling, and post-lowering automatic catalogue matching. Original RTL and all 4989 synthesized assertions retained. Unknown sources or unlisted signatures remain unresolved.',
          'source_rtl_cycles': source_rtl['coverage']['cycles'],
          'source_no_path_checks': source_rtl['coverage']['no_path_checks'],
          'native_fame_coverage': fame['coverage'], 'bad_gate_mutation_rejected': True,
          'original_undriven_outputs_not_given_values': 40,
          'rocc_native_profile_invocations': 6, 'rocc_driver_sdk_checks': 6,
          'legacy_regression_invocations': 4,
          'legacy_product_classifications': dict(collections.Counter(v for c in regressions['cases'] for v in c['classifications'].values())),
          'baseline_rocc_rtl_unchanged': integration['cases'][-1]['baseline_rtl_unchanged'],
          'source_snapshot': str(out / 'source-snapshot/manifest.json'),
          'evidence_sha256': {str(out / p): digest(out / p) for p in evidence},
          'full_matrix_complete': False, 'completed_utc': datetime.now(timezone.utc).isoformat()}
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
status_path = root / '.local/config-matrix/status.json'
status = json.loads(status_path.read_text())
status['rocc_blackbox_dependency_work'] = {**record, 'verification': str(out / 'verification.json'),
    'verification_sha256': digest(out / 'verification.json')}
status['previous_working_compiler_before_rocc_inline_dependencies'] = status['working_compiler']
status['working_compiler'] = {**record['compiler'], 'promoted': False,
    'verification': str(out / 'verification.json'), 'verification_sha256': digest(out / 'verification.json'),
    'scope': 'RoCC inline source/signature dependency checkpoint. Historical compiler/frontend matrix results remain separately pinned; full crossbar incomplete.'}
status['library_rocc_memory_counter_crossbar_v2'] = {'session_id': 79038,
    'launch': str(root / '.local/config-matrix/library-rocc-memory-counter-crossbar-v2-20261120/launch.json'),
    'compiler_sha256': record['compiler']['sha256'], 'planned_cells': 168, 'full_matrix_complete': False}
status_path.write_text(json.dumps(status, indent=2) + '\n')
print('RoCC inline source dependency checkpoint verified:6 profile compiles+SDK,4 exact legacy replays', flush=True)

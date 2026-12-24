from pathlib import Path
import collections, datetime, hashlib, json
root = Path.cwd(); work = root / '.local/config-matrix/f2-upstream64'
def load(p): return json.loads(Path(p).read_text())
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()
compiler = root / '.local/goldengate-circt-tests/goldengate-circt'
compiler_sha = sha(compiler)
native = load(root / '.local/config-matrix/f2-upstream64-native/summary.json')
regressions = load(root / '.local/config-matrix/f2-upstream64-regressions/summary.json')
prod = load(work / 'production-verification.json')
ident = load(work / 'identity-verification.json')
tests = load(work / 'focused-verification.json')
geometry = load(work / 'geometry-verification.json')
source = load(work / 'upstream-source-identity.json')
assert native['counts'] == {'compiled': 28} and regressions['counts'] == {'compiled': 8}
assert prod['passed'] and prod['verified_rows'] == 40 and len(prod['expected_capacity_rejections']) == 2
assert ident['passed'] and ident['other_platform_regression_pairs'] == 8 and ident['equivalent_setting_pairs'] == 14
assert tests['all_focused_suites_passed'] and geometry['check_returncode'] == 0 and source['passed']
artifacts = [work / n for n in ['production-verification.json', 'identity-verification.json',
             'focused-verification.json', 'geometry-verification.json', 'upstream-source-identity.json',
             'tests.log', 'config-test-fixed.log', 'python-tests.log', 'supplemental-results.json']]
for row in prod['rows']:
    assert row['compiler_sha256'] == compiler_sha and sha(row['receipt']) == row['sha256']
assert 'Ran 13 tests' in (work / 'python-tests.log').read_text() and '\nOK\n' in (work / 'python-tests.log').read_text()
src = root / 'sims/firesim/sim'
sources = [src / 'midas/src/main/scala/midas/Config.scala', src / 'midas/src/main/scala/configs/CompilerConfigs.scala',
           src / 'goldengate-circt/tools/goldengate.cpp', src / 'goldengate-circt/include/goldengate/F1Shim.h',
           src / 'goldengate-circt/test/Support/F2CompilerConfigTest.cmake',
           src / 'goldengate-circt/test/Transforms/FASEDAddressTranslationTest.cpp',
           src / 'goldengate-circt/test/Transforms/LoadMemRequestsTest.cpp',
           src / 'goldengate-circt/test/F2Platform.md']
record = {'passed': True, 'compiler_sha256': compiler_sha, 'goal_complete': False, 'full_matrix_complete': False,
          'native_base_f2_upstream_geometry_implemented': True, 'source_revision': source['revision'],
          'physical_host_memory_bytes': 1 << 36, 'physical_host_address_bits': 36, 'physical_pcim': True,
          'preserved_named_target_profile_compiles': 28, 'supplemental_compiles': 12,
          'supplemental_exact64gib_compiles': 4, 'supplemental128gib_capacity_rejections': 2,
          'other_platform_regression_compiles': 8, 'production_headers_checked': 40,
          'focused_test_suites': 13, 'python_tests': 13, 'source_native_mmio_replay_cycles': 47250,
          'independent_mmio_replay_cycles': 48000, 'replay_scope': 'Existing source and independent MMIO tests replayed on this checkpoint, including 36-bit addresses. These are repeated proofs, not new unique cycles added to earlier checkpoints.',
          'identity_pairs': 22, 'identical_products': ident['identical_products'],
          'resource_manifest_relocations': ident['path_only_resource_manifests'],
          'artifacts': {str(p): sha(p) for p in artifacts}, 'source_sha256': {str(p): sha(p) for p in sources},
          'scope_notes': ['F2Config, BaseF2Config and firesim.configs.DefaultF2Config match pinned upstream class definitions ignoring whitespace/comments.',
            'Complete local platform configuration files compiled in isolation; full SBT assembly rebuild is not claimed.',
            'Original target memory, bridge and clock constructors are retained in named-target cases. Capacity, NIC and feature compositions are separate supplemental evidence.',
            'Physical PCIM handshakes are idle in these CPU-managed recipes; FPGA-managed bridge-stream engines and default DDR alias profiles remain pending.',
            'Debug feature fragments are explicit. The old midasexamples.DefaultF2Config interpretation is not the firesim.configs recipe.',
            'AutoILA is selected in feature cases but no live target probes are claimed.',
            'Historical 16GiB F2 receipts remain pinned to earlier compilers. Broad all-target and profile/platform coverage remains incomplete.',
            'No FPGA execution, placement or timing closure is claimed.'],
          'recorded_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
(work / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
status_path = root / '.local/config-matrix/status.json'; status = load(status_path)
coverage = load(root / '.local/config-matrix/current-f2-upstream64-coverage/coverage.json')
assert coverage['compiler_sha256'] == compiler_sha
status['current_compiler_sha256'] = compiler_sha; status['current_coverage_counts'] = coverage['counts']
status['current_coverage_snapshot_compiler_sha256'] = compiler_sha
status['verified']['current_compiler_coverage'] = str(root / '.local/config-matrix/current-f2-upstream64-coverage/coverage.csv')
status['verified']['f2_upstream64_source_and_native'] = str(work / 'verification.json')
status['f2_upstream64_work'].update(status='source and native base/default geometry integrated; selected validation complete',
    verification=str(work / 'verification.json'), native_sweep_complete=True, supplemental_complete=True,
    regression_complete=True, native_passes=28, supplemental_passes=12, expected_capacity_rejections=2,
    generated_cpp_headers_verified=40, other_platform_regressions=8, full_matrix_complete=False)
status['remaining_work'][1] = 'Complete Vitis and F2 FPGA-managed bridge streams, Vitis shim and upstream default DDR profile aliases; broaden Nitefury/F2 coverage. Historical F2 16GiB evidence remains separate.'
status['f1_work']['next_step'] = 'Continue Vitis/FPGA-managed stream engines, remaining profiles and full target/modifier/partition/QSFP axes. Nitefury and F2 64GiB integration have separate validated checkpoints.'
status['goal_complete'] = False; status['previous_goal_turn_classification'] = 'progress'
status_path.write_text(json.dumps(status, indent=2) + '\n')
up_path = root / 'automation/config_matrix/upstream.json'; upstream = load(up_path)
upstream['f2']['native_verification'] = str(work.relative_to(root) / 'verification.json')
upstream['f2']['note'] = 'F2Config, BaseF2Config and firesim.configs.DefaultF2Config match the pinned upstream class definitions. Isolated complete-file Scala checks, 40 source-preserving production/supplemental compiles, two capacity rejections and eight other-platform regressions pass. Earlier 16GiB results remain historical. Full SBT assembly rebuild, FPGA-managed bridge streams and default DDR alias profiles remain pending.'
upstream['note'] = 'F2 64GiB capacity and default physical PCIM selection are integrated and validated locally. Historical 16GiB receipts remain separate. FPGA-managed bridge streams/default DDR aliases remain pending; the complete upstream tree has not been merged.'
up_path.write_text(json.dumps(upstream, indent=2) + '\n')
print(json.dumps({k:v for k,v in record.items() if k not in ['artifacts','source_sha256','scope_notes']}))

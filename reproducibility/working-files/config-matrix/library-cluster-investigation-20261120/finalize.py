from pathlib import Path
import hashlib, json, shutil, subprocess, sys
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
results = json.loads((out / 'repaired-results.json').read_text())
assert results['all_invocations_finished'] and results['sources_unchanged']
assert all(digest(p) == h for p, h in results['source_sha256'].items())
assert len(results['elaborations']) == len(results['compilations']) == 2
assert all(row['returncode'] == 0 for row in results['elaborations'])
for row in results['compilations']:
    assert row['status'] == 'compiled' and row['sdk_returncode'] == 0
    directory = Path(row['command'][row['command'].index('--output-dir') + 1])
    products, error = matrix.complete_files(directory, row['platform'])
    assert not error and products == row['products']
    assert all(digest(p) == h for p, h in row['sdk_input_sha256'].items())
original = json.loads((out / 'original-result.json').read_text())
assert original['returncode'] == 1 and original['sources_unchanged'] and original['frontend_unchanged']
stderr = (out / 'original-harness/stderr.log').read_text()
assert 'key not found: Location(sbus)' in stderr and 'TestHarness.scala:18' in stderr
fidelity = json.loads((out / 'parameters-verification.json').read_text())
comparison = json.loads((out / 'target-module-comparison.json').read_text())
assert fidelity['status'] == 'passed' and len(fidelity['only_parameter_changes']) == 4
assert len(comparison['identical_definitions']) == 1997 and not comparison['changed_definitions']
assert not comparison['only_original_definitions'] and not comparison['only_adapted_definitions']
assert all(digest(p) == h for p, h in comparison['input_sha256'].items())
verification = {'status': 'passed', 'scope': 'Original seven-core ClusterConfig with a documented source-default bus-location repair. Both original and FireSim harnesses elaborate; native F2 and Vitis publication/driver SDK checks pass. No target topology, core, cache or crossing policy removed.',
                'compiler': results['compiler'], 'frontend_sha256': results['frontend_sha256'],
                'original_source_failure': str(out / 'original-result.json'),
                'source_default_bus_repair': fidelity['only_parameter_changes'],
                'parameter_checks': 27, 'unchanged_other_configurations': 26,
                'unchanged_target_definitions_across_harnesses': 1997,
                'rocket_cores': 7, 'clusters': 4, 'platforms_compiled': ['f2', 'vitis'],
                'evidence_sha256': {str(out / p): digest(out / p) for p in [
                    'original-result.json', 'parameters-verification.json', 'target-module-comparison.json',
                    'repaired-results.json', 'frontend-build.json', 'frontend.jar']},
                'full_matrix_complete': False, 'completed_utc': datetime.now(timezone.utc).isoformat()}
matrix.write_json(out / 'verification.json', verification)

parent = root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json'
manifest = json.loads(parent.read_text())
manifest['parent_inventory'] = {'path': str(parent), 'sha256': digest(parent)}
manifest['frontend'] = str(out / 'frontend.jar')
manifest['frontend_sha256'] = digest(out / 'frontend.jar')
for relative in ['automation/config_matrix/reference/LibraryClusterLocations.scala',
                 'automation/config_matrix/reference/LibraryTopologyParameters.scala']:
    manifest['library_source_inputs'][relative] = digest(root / relative)
target = next(t for t in manifest['targets'] if t['name'].endswith('.ClusterConfig'))
target['configs'].insert(1, 'configmatrix.WithLibraryNestedClusterLocations')
target['adaptation'] += ' Repair original nested WithCluster subsystem defaults: use the parent cluster CSBUS/CCBUS for master/slave/blocker/prefix locations; retain seven cores and nested topology.'
target['reason'] = 'Original source construction bug reproduced without FireSim; four-location repair verified, both harnesses elaborate with 1997 identical target definitions, native F2/Vitis compile and SDK checks pass. Other platform/profile cells pending.'
target['parameter_record'] = str(out / 'parameters-verification.json')
target['repair_verification'] = str(out / 'verification.json')
manifest['scope'] += ' Isolated frontend adds explicit nested-cluster source-default repair only to ClusterConfig. Evidence from prior frontend remains separately pinned.'
destination = root / '.local/config-matrix/library-rocket-inventory-v3-20261120'
destination.mkdir(exist_ok=False)
matrix.write_json(destination / 'inventory.json', manifest)

# Seed a normal matrix cache only from the exact verified frontend invocation.
work = root / '.local/config-matrix/library-cluster-platforms-20261120'
work.mkdir(exist_ok=False)
key = matrix.input_identity(manifest, target)
cache = work / 'inputs' / key
cache.parent.mkdir()
shutil.copytree(out / 'repaired-firesim-harness', cache)
step = results['elaborations'][1]
assert all(digest(cache / p) == h for p, h in step['products'].items())
receipt = {**step, 'target': target['name'], 'configs': target['configs'], 'status': 'elaborated',
           'input_schema': matrix.INPUT_SCHEMA, 'frontend_top_module': manifest['library_top_module'],
           'source_result': str(out / 'repaired-results.json'), 'source_result_sha256': digest(out / 'repaired-results.json'),
           'reused_exact_products': True, 'source_inputs_unchanged': True}
matrix.write_json(cache / 'result.json', receipt)
command = ['python3', str(root / 'automation/config_matrix/library_matrix.py'), 'run',
           '--inventory', str(destination / 'inventory.json'), '--compiler', results['compiler']['path'],
           '--output', str(work), '--target', target['name'], '--baseline', '--jobs', '1',
           '--java-heap', '8G', '--elaboration-timeout', '7200', '--compile-timeout', '7200']
platforms = [p for p in manifest['platforms'] if p not in ['f2', 'vitis']]
for platform in platforms: command += ['--platform', platform]
matrix.write_json(work / 'launch.json', {'command': command, 'planned_cells': 8,
    'compiler': results['compiler'], 'frontend_sha256': manifest['frontend_sha256'],
    'scope': 'Remaining eight baseline platforms for repaired original seven-core cluster. F2/Vitis verified independently; keep frontend epochs separate.', 'full_matrix_complete': False})
status_path = root / '.local/config-matrix/status.json'
status = json.loads(status_path.read_text())
status['library_cluster_location_repair'].update(status='passed_f2_vitis',
    verification=str(out / 'verification.json'), verification_sha256=digest(out / 'verification.json'),
    inventory=str(destination / 'inventory.json'), inventory_sha256=digest(destination / 'inventory.json'),
    remaining_platform_launch=str(work / 'launch.json'))
matrix.write_json(status_path, status)
print('Cluster F2/Vitis fidelity and native checkpoint verified; eight remaining platforms prepared', flush=True)

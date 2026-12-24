from pathlib import Path
import datetime
import json
import shutil
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix
import eligibility

work = ROOT / '.local/config-matrix/debugrob-eligibility'
snapshot = ROOT / '.local/config-matrix/hardware-eligibility-inventory-20261120'
audit = json.loads((snapshot / 'audit.json').read_text())
manifest = json.loads((snapshot / 'inventory.json').read_text())
parent = Path(audit['inventory'])
assert matrix.digest(parent) == audit['inventory_sha256']
assert matrix.digest(ROOT / 'automation/config_matrix/eligibility.py') == audit['auditor_sha256']
resources = eligibility.reviewed_resources(ROOT)
for row in audit['records']:
    verified = eligibility.audit_input(Path(row['input_dir']), manifest, resources)
    assert verified == row
assert len(audit['excluded_targets']) == 5
assert len(audit['records']) == 6
assert 'Ran 26 tests' in (work / 'python-tests.log').read_text()
assert (work / 'python-tests.log').read_text().rstrip().endswith('OK')
original = json.loads(parent.read_text())
for old, new in zip(original['targets'], manifest['targets']):
    assert old['name'] == new['name']
    if old['name'] not in audit['excluded_targets']:
        assert old == new
    else:
        assert old['configs'] == new['configs']
        assert new['eligibility'] == 'excluded'
remaining = [t for t in manifest['targets'] if t['eligibility'] != 'excluded']
assert len(remaining) == 223
assert sum('variant_of' in t for t in remaining) == 4
assert matrix.digest(ROOT / '.classpath_cache/firechip.jar') == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
epoch = work / 'evidence-snapshot'
assert not epoch.exists()
files = [ROOT / 'automation/config_matrix' / name
         for name in ('eligibility.py', 'test_eligibility.py', 'ELIGIBILITY.md', 'matrix.py', 'frontend_overlay.py')]
files += [ROOT / name for name in eligibility.REVIEWED_SOURCES]
files += [ROOT / name for name in (
    'generators/chipyard/src/main/scala/config/ShuttleConfigs.scala',
    'generators/saturn/chipyard/SaturnConfigs.scala',
    'generators/rocket-chip/src/main/scala/rocket/RocketCore.scala',
    'generators/shuttle/src/main/scala/common/Configs.scala',
    'generators/shuttle/src/main/scala/exu/Core.scala')]
files += [snapshot / 'audit.json', snapshot / 'inventory.json', parent]
files += [work / name for name in ('elaborate.py', 'elaborations.json', 'elaborate.log',
    'python-tests.log', 'start-baseline.py', 'baseline-launch.json', 'baseline-priority-inventory.json',
    'finalize.py')]
for row in audit['records']:
    directory = Path(row['input_dir'])
    files += [directory / name for name in row['products']]
    files.append(directory / 'result.json')
records = []
for source in sorted(set(files)):
    destination = epoch / source.relative_to(ROOT)
    destination.parent.mkdir(parents=True, exist_ok=True)
    before = matrix.digest(source)
    shutil.copy2(source, destination)
    assert matrix.digest(destination) == before == matrix.digest(source)
    records.append({'original': str(source), 'snapshot': str(destination.relative_to(epoch)),
                    'sha256': before, 'bytes': destination.stat().st_size})
matrix.write_json(epoch / 'manifest.json', {'files': records})
verification = {'passed': True, 'scope': 'Narrow source-and-instance-proven FPGA eligibility audit',
    'excluded_targets': audit['excluded_targets'], 'verified_elaborations': 6,
    'new_current_frontend_elaborations': 4, 'known_dpi_reachable_modules':
        {r['target']: len(r['matched_external_modules']) for r in audit['records']},
    'remaining_named_candidates': 219, 'explicit_compositions': 4,
    'platform_count': len(manifest['platforms']), 'declared_grid_cells': manifest['planned_rows'],
    'python_tests_passed': 26, 'new_eligibility_tests_passed': 10,
    'parent_inventory_sha256': matrix.digest(parent),
    'audit_sha256': matrix.digest(snapshot / 'audit.json'),
    'inventory_sha256': matrix.digest(snapshot / 'inventory.json'),
    'evidence_snapshot': str(epoch / 'manifest.json'),
    'evidence_snapshot_sha256': matrix.digest(epoch / 'manifest.json'),
    'snapshot_files': len(records), 'old_inventories_unchanged': True,
    'target_architectures_or_trace_semantics_modified': False,
    'latest_baseline_launch': str(work / 'baseline-launch.json'),
    'latest_baseline_planned_cells': 2230, 'full_matrix_complete': False,
    'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
matrix.write_json(work / 'verification.json', verification)
print(json.dumps(verification, indent=2))

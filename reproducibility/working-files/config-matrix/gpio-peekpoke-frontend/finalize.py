from pathlib import Path
from collections import Counter
import datetime
import json
import shutil
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

read = lambda name: json.loads((work / name).read_text())
build = read('scalac.json')
overlay = read('frontend-build.json')
assert build['returncode'] == 0
assert all(matrix.digest(p) == h for p, h in build['source_sha256'].items())
assert matrix.digest(work / 'frontend.jar') == overlay['frontend_sha256']
assert matrix.digest(overlay['base']) == overlay['base_sha256']
tests = read('test-runs.json')
assert len(tests['runs']) == 4 and all(r['returncode'] == 0 for r in tests['runs'])
rtl = read('rtl-verification.json')
assert rtl['passed'] and rtl['vectors'] == 12048 and rtl['source_comparisons'] == 36170
assert read('aligned-peripheral-definition-comparison.json')['byte_identical']
assert not read('peripheral-definition-comparison.json')['byte_identical']
comparison = read('non-gpio-regression-comparison.json')
counts = Counter(comparison['classifications'].values())
assert counts == {'identical': 11, 'output_path_only': 1}
assert read('source-reference.json')['passed']
assert read('source-layout-verification.json')['passed']
assert {r['case']: r['word_count'] for r in read('source-layout-verification.json')['records']} == {
    'gpio': 40, 'wide-signed': 17, 'reset-only': 7}
manifest = read('inventory.json')
assert matrix.sources()[1] == manifest['sources']
target_output = ROOT / '.local/config-matrix/gpio-peekpoke-before-native-20261120'
rows = [(p, json.loads(p.read_text())) for p in target_output.glob('rows/*/result.json')]
gpio_path, gpio = next((p, r) for p, r in rows if r['target'] == 'chipyard.GPIORocketConfig')
rocket_path, rocket = next((p, r) for p, r in rows if r['target'] == 'chipyard.RocketConfig')
assert gpio['status'] == 'compile_failed' and 'requires one UInt1 reset poke, no peeks' in gpio['stderr_tail']
assert rocket['status'] == 'compiled'
assert gpio['compiler_sha256'] == rocket['compiler_sha256'] == '307673b6e56d57d6c7f315fe6770919a49aa095851f906113f609a272565762c'
assert matrix.digest(gpio['command'][0]) == gpio['compiler_sha256']
assert matrix.digest(ROOT / '.classpath_cache/firechip.jar') == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
native_build = json.loads((ROOT / '.local/config-matrix/vitis-groundtest/cmake-build.json').read_text())
assert all(matrix.digest(p) == h for p, h in native_build['protected_sha256'].items())
gpio_input = Path(gpio['input_dir'])
annotations = json.loads((gpio_input / 'FireSim.anno.json').read_text())
constructors = [a for a in annotations if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
assert len(constructors) == 1
key = constructors[0]['widgetConstructorKey']
assert len(key['pokes']) == 2 and len(key['peeks']) == 32
assert [p['fieldWidth'] for p in key['pokes']] == [1, 4]
assert not any('AnalogConst' in str(a) or 'DigitalGPIOCell' in str(a) for a in annotations)

epoch = work / 'evidence-snapshot'
assert not epoch.exists()
files = [p for p in work.rglob('*') if p.is_file() and not
         any(part in ('rtl-obj', '__pycache__') for part in p.relative_to(work).parts)]
files += [ROOT / p for p in manifest['sources']]
files += [ROOT / p for p in (
    'generators/firechip/chip/src/test/scala/GPIOBridgeTest.scala',
    'generators/firechip/chip/src/test/scala/GPIOPinModel_tb.sv',
    'automation/config_matrix/reference/PeekPokeReference.scala',
    'sims/firesim/sim/midas/src/main/scala/midas/widgets/PeekPokeIO.scala',
    'sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala',
    'sims/firesim/sim/firesim-lib/src/main/scala/bridges/PeekPokeBridge.scala',
    'sims/firesim/sim/firesim-lib/src/main/scala/bridgeutils/SerializationUtils.scala',
    'sims/firesim/sim/firesim-lib/src/main/scala/bridgeutils/SimUtils.scala',
    'generators/chipyard/src/main/scala/iocell/IOCell.scala',
    'automation/config_matrix/matrix.py', 'automation/config_matrix/frontend_overlay.py')]
for receipt, row in rows:
    files.append(receipt)
    inputs = Path(row['input_dir'])
    files.append(inputs / 'result.json')
    for name, h in row['inputs'].items():
        assert matrix.digest(inputs / name) == h
        files.append(inputs / name)
    if row['status'] == 'compiled':
        for name, h in row['products'].items():
            product = receipt.parent / 'candidate' / name
            assert matrix.digest(product) == h
            files.append(product)
records = []
for source in sorted(set(files)):
    dest = epoch / source.relative_to(ROOT)
    dest.parent.mkdir(parents=True, exist_ok=True)
    before = matrix.digest(source)
    shutil.copy2(source, dest)
    assert matrix.digest(dest) == before == matrix.digest(source)
    records.append({'original': str(source), 'snapshot': str(dest.relative_to(epoch)),
                    'sha256': before, 'bytes': dest.stat().st_size})
matrix.write_json(epoch / 'manifest.json', {'files': records})
verification = {'passed': True, 'scope': 'GPIO digital frontend and source-reference checkpoint only',
    'frontend_sha256': overlay['frontend_sha256'], 'frontend_promoted': False,
    'overlay_classes': len(overlay['class_sha256']), 'unchanged_jar_entries': overlay['unchanged_entries_verified'],
    'parameter_cases': 2, 'standalone_emitted_widths': [1, 4, 40],
    'rtl_vectors': rtl['vectors'], 'defined_source_io_cell_comparisons': rtl['source_comparisons'],
    'contending_source_samples_not_claimed_equivalent': rtl['contending_samples_not_claimed_equivalent'],
    'observed_output_controls_per_pin': 8, 'existing_gpio_peripheral_removed': False,
    'complete_gpio_peripheral_definition_identical_with_same_minimal_tweaks': True,
    'original_without_minimal_tweaks_has_separately_recorded_debug_id_width_and_monitor_differences': True,
    'peekpoke_widgets': 1, 'pokes': 2, 'peeks': 32,
    'source_reference_cases': ['gpio', 'wide-signed', 'reset-only'],
    'source_words': {'gpio': 40, 'wide-signed': 17, 'reset-only': 7},
    'non_gpio_native_regression_compiles': 1, 'non_gpio_byte_identical_products': 11,
    'non_gpio_output_path_only_products': 1, 'compiler_sha256': gpio['compiler_sha256'],
    'native_gpio_compile_passed': False, 'remaining_native_failure': gpio['stderr_tail'].strip(),
    'actual_prebinding_graph': str(work / 'pre-native-graph/post-fame-uart-control.mlir'),
    'actual_prebinding_graph_sha256': matrix.digest(work / 'pre-native-graph/post-fame-uart-control.mlir'),
    'snapshot': str(epoch / 'manifest.json'), 'snapshot_sha256': matrix.digest(epoch / 'manifest.json'),
    'snapshot_files': len(records), 'full_matrix_complete': False,
    'remaining_work': 'Implement and validate native multi-channel PeekPoke scheduling, chunk registers/MMIO, MCR transport sizing and driver port maps; replay this exact GPIO input on all platforms and profiles. Expand source generator/modifier scope as before.',
    'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
matrix.write_json(work / 'verification.json', verification)
print(json.dumps(verification, indent=2), flush=True)

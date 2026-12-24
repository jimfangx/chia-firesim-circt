from pathlib import Path
import hashlib
import json
import subprocess
import sys

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
from frontend_overlay import overlay

load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parent = base / 'ara-comments-preserved-20261123'
inventory = load(parent / 'inventory.json')
jar = Path(inventory['frontend'])
assert D(jar) == inventory['frontend_sha256']
template = base / 'radiance-tensor-abi-frontend-20261122/build-result.json'
change = load(out / 'source-change.json')
assert all(D(p) == h for p, h in change['input_sha256'].items())
protected = {root / '.classpath_cache/firechip.jar': '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',
             root / '.local/goldengate-circt-tests/goldengate-print-binding-test': '840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
assert all(D(p) == h for p, h in protected.items())
for variant in ['fixed']:
    directory = out / variant
    classes = directory / 'classes'
    classes.mkdir(exist_ok=False)
    command = load(template)['command']
    command = command[:command.index('-d')]
    command[command.index('-classpath') + 1] = str(jar)
    command += ['-d', str(classes), str(directory / 'generators/shuttle/src/main/scala/exu/Core.scala'), str(directory / 'generators/tacit/chipyard/TacitConfigs.scala')]
    pins = {str(p): D(p) for p in [Path(__file__), jar, template, directory / 'generators/shuttle/src/main/scala/exu/Core.scala',
                                  directory / 'generators/tacit/chipyard/TacitConfigs.scala', out / 'source-change.json',
                                  root / 'automation/config_matrix/frontend_overlay.py', *protected]}
    with (directory / 'scalac.log').open('w') as log:
        run = subprocess.run(command, cwd=directory, stdout=log, stderr=subprocess.STDOUT)
    record = dict(command=command, returncode=run.returncode, input_sha256=pins,
                  inputs_unchanged=all(D(p) == h for p, h in pins.items()),
                  scope='Compile exact canonical ShuttleCore and Tacit Config source into an isolated original/fixed class layer. Original layer establishes source/JAR parity; fixed layer adds only the missing trace context connection. Actual generated hardware fidelity and native recovery remain required.')
    (directory / 'build-result.json').write_text(json.dumps(record, indent=2) + '\n')
    assert record['inputs_unchanged']
    if run.returncode:
        print(variant, 'source/JAR compilation mismatch; retain complete diagnostics', flush=True)
        raise SystemExit(run.returncode)
    overlay(jar, classes, directory / 'frontend.jar', directory / 'frontend-build.json')
    import zipfile
    with zipfile.ZipFile(jar) as previous, zipfile.ZipFile(directory / 'frontend.jar') as actual:
        assert previous.namelist() == actual.namelist()
        changed_entries = [name for name in previous.namelist() if previous.read(name) != actual.read(name)]
    if variant == 'original':
        assert not changed_entries, ('Canonical source/JAR reconciliation mismatch', changed_entries)
    else:
        assert changed_entries == ['shuttle/exu/ShuttleCore.class'], changed_entries
    (directory / 'entry-parity.json').write_text(json.dumps(dict(status='passed_exact_JAR_entry_parity' if variant == 'original' else 'passed_only_ShuttleCore_class_changed', changed_entries=changed_entries, source_directory_preserves_original_relative_filenames=True), indent=2) + '\n')
    reconciliation = out / 'class-parity/verification.json'
    assert load(reconciliation)['status'] == 'passed_original_source_JAR_identity_except_two_JVM_debug_line_tables'
    child = json.loads(json.dumps(inventory))
    layer = load(directory / 'frontend-build.json')
    child.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'])
    child['sources'].update({str(p.relative_to(root)): D(p) for p in
                             [directory / 'generators/shuttle/src/main/scala/exu/Core.scala', directory / 'generators/tacit/chipyard/TacitConfigs.scala', Path(__file__)]})
    child['frontend_layer_evidence'].update({str(p): D(p) for p in
                                            [directory / 'build-result.json', directory / 'frontend-build.json', reconciliation]})
    child['scope'] += ' Isolated ' + variant + ' canonical ShuttleCore/Tacit source reconciliation layer; actual hardware parity and context-only repair verification required.'
    (directory / 'inventory.json').write_text(json.dumps(child, indent=2) + '\n')
    assert all(D(p) == h for p, h in pins.items())
    print(variant, 'isolated frontend built', layer['frontend_sha256'], flush=True)
assert all(D(p) == h for p, h in protected.items())

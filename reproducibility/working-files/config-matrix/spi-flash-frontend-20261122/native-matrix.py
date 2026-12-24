from pathlib import Path
from datetime import datetime, timezone
import copy, json, shutil, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
work = out / 'native-matrix'
work.mkdir(exist_ok=False)
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
from verify_blackboxes import audit

load = lambda p: json.loads(Path(p).read_text())
digest = matrix.digest
parent = root / '.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json'
manifest = copy.deepcopy(load(parent))
layer = load(out / 'frontend-build.json')
elab = load(out / 'elaboration-results.json')
assert elab['all_invocations_finished'] and len(elab['elaborations']) == 6
assert all(digest(p) == h for p, h in elab['input_sha256'].items())
assert all(s['returncode'] == 0 for s in elab['elaborations'])
manifest.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'])
manifest['sources'][str((out / 'SPIFlashBridge.scala').relative_to(root))] = digest(out / 'SPIFlashBridge.scala')
manifest['frontend_layer_evidence'].update({str(p): digest(p) for p in [out / 'build-result.json', out / 'frontend-build.json']})
selected = [s for s in elab['elaborations'] if s['mode'] == 'firesim']
fidelity = []
for step in selected:
    target = next(t for t in manifest['targets'] if t['name'] == step['target'])
    target['configs'] = step['configs']
    target['adaptation'] += ' Original SPI controller retained, analog pad boundary digitized and original-source flash backend described by per-port metadata. Runtime coordinator integration remains pending.'
    proofpath = out / (target['name'].rsplit('.', 1)[-1] + '-digitaltop-comparison.json')
    proof = load(proofpath)
    assert proof['status'] == 'passed' and all(digest(p) == h for p, h in proof['input_sha256'].items())
    source = Path(step['output'])
    annos = load(source / 'FireSim.anno.json')
    pps = [a for a in annos if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
    assert len(pps) == 1
    metadata = list(step['spi_metadata'].values())
    assert len(metadata) == 1
    meta = metadata[0]
    assert meta['read_only'] == ('SmallSPI' not in target['name'])
    assert meta['capacity_bytes'] == (1048576 if 'SmallSPI' in target['name'] else 268435456)
    assert meta['requires_source_backend'] and meta['requires_step_one_coordinator']
    key = pps[0]['widgetConstructorKey']
    peeks = {p['name']: p['fieldWidth'] for p in key['peeks']}
    pokes = {p['name']: p['fieldWidth'] for p in key['pokes']}
    assert peeks[meta['request']] == 11 and pokes[meta['response']] == 4
    assert len(pokes) == 2 and pokes['reset'] == 1
    fidelity.append({'target': target['name'], 'digitaltop_comparison_sha256': digest(proofpath),
                     'identical_definitions': proof['identical_reachable_definitions'], 'spi_metadata': meta})
    destination = work / 'inputs' / matrix.input_identity(manifest, target)
    shutil.copytree(source, destination)
    products = {str(f.relative_to(destination)): digest(f) for f in destination.rglob('*') if f.is_file()}
    matrix.write_json(destination / 'result.json', {'status': 'elaborated', 'input_schema': matrix.INPUT_SCHEMA,
        'target': target['name'], 'configs': target['configs'], 'products': products,
        'resources': step['resources'], 'original_elaboration': step,
        'runtime_integration_complete': False})

inventory = work / 'inventory.json'
manifest['scope'] += ' SPI pin-exchange adaptation with source/parameter metadata; native transforms only until runtime coordinator is integrated.'
matrix.write_json(inventory, manifest)
proof = root / '.local/config-matrix/hls-external-dependencies-v2-20261122'
compiler = load(proof / 'compiler.json')
assert digest(compiler['path']) == compiler['sha256']
pins = {str(p): digest(p) for p in [inventory, Path(__file__), out / 'elaboration-results.json',
        out / 'frontend.jar', proof / 'compiler.json', root / 'automation/config_matrix/chipyard_matrix.py',
        root / 'automation/config_matrix/matrix.py', root / 'automation/config_matrix/verify_sdk.py']}
record = {'status': 'running', 'input_sha256': pins, 'compiler': compiler, 'fidelity': fidelity,
          'started_utc': datetime.now(timezone.utc).isoformat(), 'phases': [],
          'runtime_integration_complete': False, 'full_matrix_complete': False,
          'scope': 'Three original SPI DigitalTop configurations through native compiler on all ten platforms, SDK constructor/resource checks and preserved pin metadata. Runtime source backend and cycle coordinator integration remain required; this is not a whole SPI execution claim.'}
def save():
    assert all(digest(p) == h for p, h in pins.items())
    matrix.write_json(work / 'launch.json', record)

base = ['python3', str(root / 'automation/config_matrix/chipyard_matrix.py'), 'run', '--inventory', str(inventory),
        '--compiler', compiler['path'], '--output', str(work), '--baseline', '--jobs', '1',
        '--elaboration-timeout', '604800', '--compile-timeout', '604800']
for step in selected:
    base += ['--target', step['target']]
save()
for label, platforms in [('first3', ['f2']), ('all30', list(manifest['platforms']))]:
    cmd = base.copy()
    for platform in platforms:
        cmd += ['--platform', platform]
    phase = {'name': label, 'command': cmd, 'planned_cells': len(platforms) * 3}
    record['phases'].append(phase)
    save()
    with (work / (label + '-native.log')).open('w') as log:
        result = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    phase['native_returncode'] = result.returncode
    save()
    assert result.returncode == 0
    shutil.copy2(work / 'summary.json', work / (label + '-summary.json'))
    cmd = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(work),
           '--output', str(work / 'sdk'), '--probe', str(root / '.local/config-matrix/lbp32/header-probe.cc')]
    with (work / (label + '-sdk.log')).open('w') as log:
        result = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    phase['sdk_returncode'] = result.returncode
    save()
    assert result.returncode == 0
    rows = []
    for f in work.glob('rows/*/result.json'):
        row = load(f)
        assert row['status'] == 'compiled'
        candidate = f.parent / 'candidate'
        src = Path(row['input_dir'])
        resource = audit(src / 'FireSim.fir', src / 'FireSim.anno.json', candidate)
        assert resource['status'] == 'passed', resource['errors']
        meta = next(x['spi_metadata'] for x in fidelity if x['target'] == row['target'])
        header = (candidate / 'FireSim-generated.const.h').read_text()
        assert meta['request'] in header and meta['response'] in header
        rows.append({'row_id': row['row_id'], 'target': row['target'], 'platform': row['platform'],
                     'receipt_sha256': digest(f), 'resources': resource, 'runtime_integration_complete': False})
    assert len(rows) == phase['planned_cells']
    matrix.write_json(work / (label + '-verification.json'), {'status': 'passed', 'verified_cells': len(rows),
        'fidelity': fidelity, 'rows': rows, 'runtime_integration_complete': False, 'full_matrix_complete': False})
    phase['fully_verified_native_sdk_resources'] = True
    print('SPI original controller native phase', label, len(rows), flush=True)
    save()
record.update(status='passed', all_invocations_finished=True, finished_utc=datetime.now(timezone.utc).isoformat())
save()

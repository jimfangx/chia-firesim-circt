from pathlib import Path
import hashlib, json, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
from frontend_overlay import overlay

digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
manifest = json.loads((root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json').read_text())
assert digest(manifest['frontend']) == manifest['frontend_sha256']
original = json.loads((root / '.local/config-matrix/library-rocket-adapter/v2/attempt0/compile-command.json').read_text())['command']
command = original[:original.index('-d')]
command[command.index('-classpath') + 1] = manifest['frontend']
classes = out / 'classes'
classes.mkdir(exist_ok=False)
sources = [root / 'automation/config_matrix/reference/LibraryClusterLocations.scala',
           root / 'automation/config_matrix/reference/LibraryTopologyParameters.scala']
command += ['-d', str(classes)] + list(map(str, sources))
inputs = {str(p): digest(p) for p in sources}
inputs[manifest['frontend']] = manifest['frontend_sha256']
protected = {str(p): digest(p) for p in [root / '.classpath_cache/firechip.jar',
             root / '.local/goldengate-circt-tests/goldengate-print-binding-test']}
with (out / 'compile.log').open('w') as log:
    run = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
record = {'command': command, 'input_sha256': inputs, 'protected_sha256': protected,
          'returncode': run.returncode,
          'inputs_unchanged': all(digest(p) == h for p, h in inputs.items()),
          'protected_preserved': all(digest(p) == h for p, h in protected.items())}
(out / 'compile-result.json').write_text(json.dumps(record, indent=2) + '\n')
print('Cluster location adapter Scala compile', run.returncode, flush=True)
if run.returncode:
    print((out / 'compile.log').read_text()[-5000:], flush=True)
assert run.returncode == 0 and record['inputs_unchanged'] and record['protected_preserved']
overlay(Path(manifest['frontend']), classes, out / 'frontend.jar', out / 'frontend-build.json')
names = out / 'candidate-configs.txt'
names.write_text('\n'.join(t['name'] for t in manifest['targets']) + '\n')
command = [manifest['java'], '-Xmx2G', '-cp', str(out / 'frontend.jar'),
           'configmatrix.LibraryClusterLocationParameters', str(names)]
with (out / 'parameters.jsonl').open('w') as stdout, (out / 'parameters.log').open('w') as stderr:
    run = subprocess.run(command, stdout=stdout, stderr=stderr)
assert run.returncode == 0, (out / 'parameters.log').read_text()[-5000:]
rows = [json.loads(line) for line in (out / 'parameters.jsonl').read_text().splitlines() if line.startswith('{')]
assert len(rows) == 27
changes = []
def differences(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        assert a.keys() == b.keys(), path
        return sum((differences(a[k], b[k], path + '/' + k) for k in a), [])
    if isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), path
        return sum((differences(x, y, path + '/' + str(i)) for i, (x, y) in enumerate(zip(a, b))), [])
    return [] if a == b else [{'path': path, 'original': a, 'repaired': b}]
for row in rows:
    assert row['originalTopology'] == row['repairedTopology'], row['name']
    if not row['name'].endswith('.ClusterConfig'):
        assert row['original'] == row['repaired'], row['name']
        continue
    original, repaired = row['original'], row['repaired']
    assert original['numTiles'] == repaired['numTiles'] == 7
    nested = next(t for t in original['tiles'] if t['location'] == {'type': 'InCluster', 'fields': {'id': 2}})
    assert len(nested['clusters']) == 1 and nested['clusters'][0]['fields']['clusterParams']['fields']['clusterId'] == 3
    # A bus location changes its case-class shape (SBUS -> CSBUS(2)), so compare
    # those four values explicitly, then restore them and compare everything.
    normalized = json.loads(json.dumps(repaired))
    fixed = next(t for t in normalized['tiles'] if t['location'] == nested['location'])
    before = nested['clusters'][0]['fields']['crossingParams']['fields']
    after = fixed['clusters'][0]['fields']['crossingParams']['fields']
    for keys, expected in [(('master', 'fields', 'where'), 'CSBUS'),
                           (('slave', 'fields', 'where'), 'CCBUS'),
                           (('slave', 'fields', 'blockerCtrlWhere'), 'CCBUS'),
                           (('mmioBaseAddressPrefixWhere',), 'CCBUS')]:
        old, new = before, after
        for key in keys[:-1]: old, new = old[key], new[key]
        key = keys[-1]
        assert new[key] == {'type': expected, 'fields': {'clusterId': 2}}, new[key]
        changes.append({'keys': keys, 'original': old[key], 'repaired': new[key]})
        new[key] = old[key]
    assert original == normalized, 'Unexpected architectural change'
verification = {'status': 'passed', 'frontend_sha256': digest(out / 'frontend.jar'),
                'cases': len(rows), 'unchanged_cases': 26, 'cluster_cores': 7,
                'cluster_parent': {'3': 2}, 'only_parameter_changes': changes,
                'all_cache_topology_parameters_unchanged': True,
                'scope': 'Parameter fidelity only; elaboration and native compilation still required.'}
(out / 'parameters-verification.json').write_text(json.dumps(verification, indent=2) + '\n')
print('Cluster location parameter fidelity passed', flush=True)

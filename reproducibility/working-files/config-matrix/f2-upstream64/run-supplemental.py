from pathlib import Path
import json, os, shutil, sys, time
root = Path.cwd()
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
work = root / '.local/config-matrix/f2-upstream64'
compiler = root / '.local/goldengate-circt-tests/goldengate-circt'
sha = matrix.digest(compiler)
pinned = work / ('compiler-' + sha)
if not pinned.exists():
    shutil.copy2(compiler, pinned)
cases = []
for receipt in (root / '.local/config-matrix/f1-capacity/inputs').glob('*/result.json'):
    source = json.loads(receipt.read_text())
    cfg = source.get('configs', [])
    if not cfg or not any('SixtyFour' in c or 'TwentyEight' in c for c in cfg):
        continue
    capacity = 128 if 'TwentyEight' in cfg[0] else 64
    for profile in ['BaseF2Config', 'FCFS16GBQuadRankLLC4MB_BaseF2Config'] if capacity == 64 else ['BaseF2Config']:
        cases.append({'name': f'{cfg[-1]}-{capacity}-{profile}', 'source': str(receipt.parent),
                      'profile': profile, 'capacity_gib': capacity, 'expect_capacity_rejection': capacity == 128})
for count in [1, 2]:
    for profile in ['BaseF2Config', 'DefaultF2Config']:
        cases.append({'name': f'nic{count}-{profile}', 'source': str(root / f'.local/config-matrix/nitefury-streams/nic{count}/input'),
                      'profile': profile, 'nic_count': count})
for counter in ['WithAutoCounter', 'WithAutoCounterPrintf']:
    profile = counter + '_WithSynthAsserts_WithPrintfSynthesis_WithMultiCycleRamModels_WithModelMultiThreading_WithAutoILA_ILADepth2048_FCFS16GBQuadRankLLC4MB_DefaultF2Config'
    cases.append({'name': counter, 'source': str(root / '.local/config-matrix/nitefury-streams/features/input'), 'profile': profile, 'counter': counter})
# Exercise the unqualified firesim.configs default on the same preserved inputs.
manifest = json.loads((root / '.local/config-matrix/catalog-f2-upstream64/inventory.json').read_text())
for name in ['chipyard.RocketConfig', 'chipyard.TraceGenConfig']:
    target = next(t for t in manifest['targets'] if t['name'] == name)
    source = root / '.local/config-matrix/f2-upstream64-native/inputs' / matrix.input_identity(manifest, target)
    cases.append({'name': name + '-DefaultF2Config', 'source': str(source), 'profile': 'DefaultF2Config'})
matrix.write_json(work / 'supplemental-plan.json', cases)
results = []
for case in cases:
    source = Path(case['source'])
    receipt = source / 'result.json'
    if not receipt.exists():
        print('Waiting for the active native sweep to elaborate', case['name'], flush=True)
        deadline = time.monotonic() + 3600
        while not receipt.exists() and time.monotonic() < deadline:
            time.sleep(2)
    metadata = json.loads(receipt.read_text())
    assert metadata.get('returncode', 0) == 0 and metadata.get('status', 'elaborated') == 'elaborated', source
    for name, expected in metadata['products'].items():
        assert matrix.digest(source / name) == expected, name
    output = work / 'supplemental' / case['name']
    candidate = output / 'candidate'
    command = [str(pinned), str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(candidate), '--compile-baseline', '--platform-config', case['profile'], '--nic-mode=normal']
    row = matrix.execute(command, output, 3600, dict(os.environ))
    row.update(case=case, compiler_sha256=sha, source_receipt=str(receipt), source_receipt_sha256=matrix.digest(receipt))
    if row['returncode'] == 0:
        products, error = matrix.complete_files(candidate, 'f2')
        assert error is None, error
        row['products'] = products
    matrix.write_json(output / 'result.json', row)
    results.append(row)
    print(case['name'], row['returncode'], row['stderr_tail'][-300:], flush=True)
matrix.write_json(work / 'supplemental-results.json', results)
assert all(('allocation exceeds physical host memory capacity' in r['stderr_tail'] and r['returncode'] != 0)
           if r['case'].get('expect_capacity_rejection') else r['returncode'] == 0 for r in results)

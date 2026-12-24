from pathlib import Path
import json, os, shutil, sys
root = Path.cwd(); work = root / '.local/config-matrix/ddr-organizations'
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
compiler = root / '.local/goldengate-circt-tests/goldengate-circt'
sha = matrix.digest(compiler); pinned = work / ('compiler-' + sha)
if not pinned.exists(): shutil.copy2(compiler, pinned)
cases = []
for target in ['chipyard.RocketConfig', 'chipyard.TraceGenConfig']:
    source = None
    for receipt in (root / '.local/config-matrix/f2-upstream64-native/rows').glob('*/result.json'):
        d = json.loads(receipt.read_text())
        if d['target'] == target and d['status'] == 'compiled': source = d['input_dir']; break
    assert source
    for alias, bits, profile in [('DefaultF2FRFCFS16GBQuadRankConfig', 34, 'frfcfs'),
                                  ('DefaultF2FRFCFS64GBQuadRankConfig', 36, 'frfcfs'),
                                  ('DefaultF2LLCConfig', 36, 'frfcfs-llc')]:
        cases.append({'name': target + '-' + alias, 'source': source, 'platform': 'f2',
                      'recipe': alias, 'size_bits': bits, 'profile': profile, 'kind': 'alias'})
for receipt in (root / '.local/config-matrix/f1-capacity/inputs').glob('*/result.json'):
    d = json.loads(receipt.read_text()); configs = d.get('configs', [])
    if not configs or not any('SixtyFour' in c or 'TwentyEight' in c for c in configs): continue
    capacity = 128 if 'TwentyEight' in configs[0] else 64
    for fragment, profile in [('FRFCFS64GBQuadRank', 'frfcfs'), ('FRFCFS64GBQuadRankLLC4MB', 'frfcfs-llc')] if capacity == 64 else [('FRFCFS64GBQuadRankLLC4MB', 'frfcfs-llc')]:
        cases.append({'name': f'{configs[-1]}-{capacity}-{fragment}', 'source': str(receipt.parent),
                      'platform': 'f2', 'recipe': fragment + '_BaseF2Config', 'size_bits': 36,
                      'profile': profile, 'kind': 'capacity', 'capacity_gib': capacity,
                      'expect_capacity_rejection': capacity == 128})
for counter in ['WithAutoCounter', 'WithAutoCounterPrintf']:
    for fragment, bits, profile in [('FCFS8GBQuadRankLLC4MB', 33, 'fcfs-llc'),
                                     ('FRFCFS64GBQuadRankLLC4MB', 36, 'frfcfs-llc')]:
        for platform in ['corigin', 'f2']:
            recipe = counter + '_WithSynthAsserts_WithPrintfSynthesis_WithMultiCycleRamModels_WithModelMultiThreading_WithAutoILA_ILADepth2048_' + fragment + '_' + matrix.PLATFORMS[platform]
            cases.append({'name': counter + '-' + fragment + '-' + platform, 'platform': platform,
                          'source': str(root / '.local/config-matrix/nitefury-streams/features/input'),
                          'recipe': recipe, 'size_bits': bits, 'profile': profile,
                          'kind': 'features', 'counter': counter})
for fragment, bits, profile in [('FCFS8GBQuadRankLLC4MB', 33, 'fcfs-llc'),
                                 ('FRFCFS64GBQuadRankLLC4MB', 36, 'frfcfs-llc')]:
    for platform in ['nitefury', 'f2']:
        cases.append({'name': 'nic2-' + fragment + '-' + platform, 'platform': platform,
                      'source': str(root / '.local/config-matrix/nitefury-streams/nic2/input'),
                      'recipe': fragment + '_' + matrix.PLATFORMS[platform], 'size_bits': bits,
                      'profile': profile, 'kind': 'nic', 'nic_count': 2})
assert len(cases) == 24
matrix.write_json(work / 'supplemental-plan.json', cases)
results = []
for case in cases:
    source = Path(case['source']); receipt = source / 'result.json'
    metadata = json.loads(receipt.read_text())
    assert metadata.get('returncode', 0) == 0 and metadata.get('status', 'elaborated') == 'elaborated'
    for name, expected in metadata['products'].items(): assert matrix.digest(source / name) == expected, name
    directory = work / 'supplemental' / case['name']; candidate = directory / 'candidate'
    command = [str(pinned), str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(candidate), '--compile-baseline', '--platform-config', case['recipe'], '--nic-mode=normal']
    result = matrix.execute(command, directory, 3600, dict(os.environ))
    result.update(case=case, compiler_sha256=sha, source_receipt=str(receipt), source_receipt_sha256=matrix.digest(receipt))
    if result['returncode'] == 0:
        products, error = matrix.complete_files(candidate, case['platform']); assert error is None, error
        result['products'] = products
    matrix.write_json(directory / 'result.json', result); results.append(result)
    print(case['name'], result['returncode'], result['stderr_tail'][-500:], flush=True)
matrix.write_json(work / 'supplemental-results.json', results)
assert all((r['returncode'] != 0 and 'allocation exceeds physical host memory capacity' in r['stderr_tail'])
           if r['case'].get('expect_capacity_rejection') else r['returncode'] == 0 for r in results)

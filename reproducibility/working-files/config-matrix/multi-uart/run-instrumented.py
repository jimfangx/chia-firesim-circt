from pathlib import Path
import json, os, sys
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'multi-uart'
sys.path.insert(0, str(root / 'automation/config_matrix')); import matrix
compiler = work / 'compiler-05a867b98320f089d8a6763af6f3980fa726f018cae1306f03da9cb0fb1b4823'
inputs = {json.loads(p.read_text())['target']: p.parent for p in (work / 'before-native/inputs').glob('*/result.json')}
assert set(inputs) == {'chipyard.MultiUART2RocketConfig', 'chipyard.MultiUART4RocketConfig'}
cases = []
for target, source in inputs.items():
    metadata = json.loads((source / 'result.json').read_text()); assert metadata['status'] == 'elaborated'
    for n, h in metadata['products'].items(): assert matrix.digest(source / n) == h
    for counter, memory in [('WithAutoCounter', 'FCFS8GBQuadRankLLC4MB'), ('WithAutoCounterPrintf', 'FRFCFS64GBQuadRankLLC4MB')]:
        for platform in ['f2', 'corigin', 'nitefury']:
            recipe = '_'.join([counter, 'WithSynthAsserts', 'WithPrintfSynthesis', 'WithMultiCycleRamModels',
                               'WithModelMultiThreading', 'WithAutoILA', 'ILADepth2048', memory, matrix.PLATFORMS[platform]])
            cases.append({'target': target, 'source': str(source), 'counter': counter, 'memory': memory,
                          'platform': platform, 'recipe': recipe, 'uart_count': 4 if '4Rocket' in target else 2})
matrix.write_json(work / 'instrumented-plan.json', cases)
rows = []
for case in cases:
    name = case['target'] + '-' + case['counter'] + '-' + case['platform']; directory = work / 'instrumented' / name
    source = Path(case['source']); command = [str(compiler), str(source / 'FireSim.fir'), '--annotation-file',
        str(source / 'FireSim.anno.json'), '--output-dir', str(directory / 'candidate'), '--compile-baseline',
        '--platform-config', case['recipe'], '--nic-mode=normal']
    result = matrix.execute(command, directory, 3600, dict(os.environ))
    result.update(case=case, compiler_sha256=matrix.digest(compiler), source_receipt=str(source / 'result.json'),
                  source_receipt_sha256=matrix.digest(source / 'result.json'))
    if result['returncode'] == 0:
        result['products'], error = matrix.complete_files(directory / 'candidate', case['platform']); assert error is None, error
    matrix.write_json(directory / 'result.json', result); rows.append(result)
    print(name, result['returncode'], result['stderr_tail'][-800:], flush=True)
matrix.write_json(work / 'instrumented-results.json', rows)
assert all(d['returncode'] == 0 for d in rows)

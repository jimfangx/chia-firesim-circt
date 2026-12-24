from pathlib import Path
import json, os, sys
root = Path.cwd(); work = root / '.local/config-matrix/ddr-organizations'
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
before = work / 'before-bf20c4084e32f38495f6a5a786d72a685cb59dd4862976173efccdfb4e837eac'
current = work / 'compiler-db6e0a607f1fa335bd25ac1cef0f952b5255b6381b9c37cf70f450cfab21c4a0'
cases = []
for p in (root / '.local/config-matrix/ddr-organizations-regressions/rows').glob('*/result.json'):
    d = json.loads(p.read_text())
    if d['platform'] == 'corigin' and not d['settings']['memory']:
        cases.append(('corigin-FRFCFS16GBQuadRankLLC4MB-before', before, Path(d['input_dir']),
                      'FRFCFS16GBQuadRankLLC4MB_BaseCorigineMimicTurboGTConfig', 'corigin'))
for target in ['chipyard.RocketConfig', 'chipyard.TraceGenConfig']:
    d = json.loads((work / 'supplemental' / (target + '-DefaultF2FRFCFS16GBQuadRankConfig') / 'result.json').read_text())
    cases.append((target + '-explicit-FRFCFS16GBQuadRank', current, Path(d['case']['source']),
                  'FRFCFS16GBQuadRank_DefaultF2Config', 'f2'))
assert len(cases) == 3
for name, compiler, source, recipe, platform in cases:
    directory = work / 'identity-references' / name
    assert not (directory / 'result.json').exists(), 'avoid overwriting an existing observation'
    metadata = json.loads((source / 'result.json').read_text())
    for n, expected in metadata['products'].items(): assert matrix.digest(source / n) == expected
    command = [str(compiler), str(source / 'FireSim.fir'), '--annotation-file', str(source / 'FireSim.anno.json'),
               '--output-dir', str(directory / 'candidate'), '--compile-baseline', '--platform-config', recipe,
               '--nic-mode=normal']
    result = matrix.execute(command, directory, 3600, dict(os.environ))
    result.update(compiler_sha256=matrix.digest(compiler), inputs=metadata['products'], source_receipt=str(source / 'result.json'),
                  source_receipt_sha256=matrix.digest(source / 'result.json'), recipe=recipe, platform=platform)
    if result['returncode'] == 0:
        result['products'], error = matrix.complete_files(directory / 'candidate', platform)
        assert error is None, error
    matrix.write_json(directory / 'result.json', result)
    print(name, result['returncode'], result['stderr_tail'][-500:], flush=True)
    assert result['returncode'] == 0

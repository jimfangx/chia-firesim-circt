from pathlib import Path
import json, os, sys
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'multi-uart'
sys.path.insert(0, str(root / 'automation/config_matrix')); import matrix
compiler = work / 'compiler-05a867b98320f089d8a6763af6f3980fa726f018cae1306f03da9cb0fb1b4823'
references = []
for folder in ['ddr-organizations-regressions', 'ddr-organizations-native', 'f2-upstream64-native']:
    for p in (base / folder / 'rows').glob('*/result.json'):
        d = json.loads(p.read_text()); keep = False
        if folder == 'ddr-organizations-regressions': keep = not d['settings']['memory']
        elif folder == 'ddr-organizations-native':
            keep = d['settings']['memory'] == 'FRFCFS64GBQuadRankLLC4MB' and (
                (d['target'] == 'chipyard.RocketConfig' and d['platform'] == 'f2') or
                (d['target'] == 'chipyard.TraceGenConfig' and d['platform'] in ['f2', 'nitefury']))
        else: keep = d['target'] == 'chipyard.EmptyChipTopConfig' and not d['settings']['memory']
        if keep: assert d['status'] == 'compiled'; references.append((p, d))
assert len(references) == 8
rows = []
for ref, d in references:
    name = d['target'] + '-' + d['platform'] + '-' + (d['settings']['memory'] or 'default')
    directory = work / 'regressions' / name
    source = Path(d['input_dir']); metadata = json.loads((source / 'result.json').read_text())
    assert d['inputs'] == metadata['products']
    for n, h in d['inputs'].items(): assert matrix.digest(source / n) == h
    command = list(d['command']); command[0] = str(compiler)
    command[command.index('--output-dir') + 1] = str(directory / 'candidate')
    result = matrix.execute(command, directory, 3600, dict(os.environ))
    result.update(compiler_sha256=matrix.digest(compiler), reference_receipt=str(ref),
                  reference_receipt_sha256=matrix.digest(ref), inputs=d['inputs'], source_receipt=str(source / 'result.json'),
                  source_receipt_sha256=matrix.digest(source / 'result.json'), target=d['target'], platform=d['platform'], settings=d['settings'])
    if result['returncode'] == 0:
        result['products'], error = matrix.complete_files(directory / 'candidate', d['platform']); assert error is None, error
    matrix.write_json(directory / 'result.json', result); rows.append(result)
    print(name, result['returncode'], result['stderr_tail'][-500:], flush=True)
matrix.write_json(work / 'regression-results.json', rows)
assert all(d['returncode'] == 0 for d in rows)

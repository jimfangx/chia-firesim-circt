from pathlib import Path
import collections, json, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix
digest = matrix.digest
compiler = json.loads((out / 'compiler.json').read_text())
assert digest(compiler['path']) == compiler['sha256']
previous = root / '.local/config-matrix/fased-optional-edge/regression-results.json'
reference = json.loads(previous.read_text())
assert reference['all_invocations_finished'] and all(c['passed'] for c in reference['cases'])
plans = [{**row, 'reference_receipt': str(previous), 'reference_receipt_sha256': digest(previous)} for row in reference['cases']]
extra_path = root / '.local/config-matrix/rocc-blackbox-dependencies/integration-results.json'
extra = json.loads(extra_path.read_text())
for row in extra['cases']:
    if row['name'] in ['f2-asserts', 'f2-banked-csv-asserts', 'f2-fcfs-printf-asserts']:
        plans.append({**row, 'target': 'freechips.rocketchip.system.RoccExampleConfig',
            'reference_receipt': str(extra_path), 'reference_receipt_sha256': digest(extra_path),
            'compiler_sha256': extra['compiler']['sha256']})
assert len(plans) == 7
record = {'compiler': compiler, 'planned_cases': len(plans), 'cases': [], 'all_invocations_finished': False,
          'scope': 'Four immediate7d361 controls plus three preserved RoCC bare-LBP/banked-DDR/FCFS profiles from48028. Actual compiler/frontend epochs remain pinned; seven exact whole-design replays.', 'full_matrix_complete': False}
matrix.write_json(out / 'regression-results.json', record)
for index, row in enumerate(plans):
    command = row['command'].copy()
    old = Path(command[command.index('--output-dir') + 1])
    directory = out / ('regression-' + str(index))
    assert not directory.exists()
    old_products, error = matrix.complete_files(old, row['platform'])
    assert not error and old_products == row['products']
    input_paths = [Path(command[1]), Path(command[command.index('--annotation-file') + 1])]
    inputs = {str(p): digest(p) for p in input_paths}
    command[0] = compiler['path']
    command[command.index('--output-dir') + 1] = str(directory)
    with (out / ('regression-' + str(index) + '.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    products, error = matrix.complete_files(directory, row['platform']) if run.returncode == 0 else ({}, 'native compile failed')
    classifications = {}
    if run.returncode == 0 and not error:
        assert products.keys() == old_products.keys()
        for name in products:
            a, b = (old / name).read_bytes(), (directory / name).read_bytes()
            classifications[name] = ('identical' if a == b else 'output_path_only'
                if a.replace(str(old).encode(), b'<OUT>') == b.replace(str(directory).encode(), b'<OUT>') else 'changed')
    case = {'target': row['target'], 'platform': row['platform'], 'command': command,
            'reference_receipt': row['reference_receipt'], 'reference_receipt_sha256': row['reference_receipt_sha256'],
            'reference_compiler_sha256': row.get('compiler_sha256', reference['compiler']['sha256']),
            'input_sha256': inputs, 'returncode': run.returncode, 'products': products,
            'output_error': error, 'classifications': classifications}
    case['passed'] = run.returncode == 0 and not error and 'changed' not in classifications.values()
    if not case['passed']:
        case['log_tail'] = (out / ('regression-' + str(index) + '.log')).read_text()[-5000:]
    assert all(digest(p) == h for p, h in inputs.items())
    record['cases'].append(case)
    record['all_cases_so_far_passed'] = all(c['passed'] for c in record['cases'])
    matrix.write_json(out / 'regression-results.json', record)
    print('LatencyPipe+LLC legacy regression', row['target'], row['platform'], case['passed'],
          dict(collections.Counter(classifications.values())), flush=True)
record['all_invocations_finished'] = True
matrix.write_json(out / 'regression-results.json', record)

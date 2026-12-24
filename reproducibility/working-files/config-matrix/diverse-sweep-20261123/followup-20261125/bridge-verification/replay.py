"""Validate exact original pre-Vivado inputs with a pinned compiler build."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

work = Path(__file__).resolve().parent
root = work.parents[4]
queue = work.parents[1] / 'queue'
build = root / '.local/goldengate-circt-tests/goldengate-circt'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


compiler_sha = sha(build)
compiler = work / ('goldengate-circt-' + compiler_sha)
if not compiler.exists():
    shutil.copy2(build, compiler)
assert sha(compiler) == compiler_sha
failures = {row['index']: row for row in
            json.loads((queue / 'failure-handoff.json').read_text())['failures']}
events = [json.loads(line) for line in (queue / 'results.jsonl').read_text().splitlines()]
started = {r['case_id']: r for r in events if r['event'] == 'started'}
compiled = {r.get('index'): r for r in events if r['event'] == 'terminal' and r['status'] == 'compiled'}
sys.path.insert(0, str(root / 'automation/config_matrix'))
from matrix import complete_files



def replay(index):
    tag = f'{index}-{compiler_sha[:12]}'
    dest = work / tag
    dest.mkdir(exist_ok=False)
    if index in failures:
        case = failures[index]['case']
        receipt = failures[index]['failure_receipt']
        cmd = receipt.get('native_command') or receipt.get('native_result', {}).get('command')
        inputs = receipt.get('input_hashes') or receipt.get('native_result', {}).get('inputs')
    else:
        terminal = compiled[index]
        case = terminal['case']
        runner = started[terminal['case_id']]['command']
        location = Path(runner[runner.index('--output')+1])
        matches = []
        for p in location.glob('rows/*/result.json'):
            row = json.loads(p.read_text())
            if (row['target'], row['platform'], row['settings'], row['status']) == (
                case['target'], case['platform'], case['settings'], 'compiled'
            ):
                matches.append(row)
        assert len(matches) == 1
        cmd, inputs = matches[0]['command'], matches[0]['inputs']
    assert cmd and '--compile-baseline' in cmd
    for name, expected in inputs.items():
        assert sha(Path(cmd[1]).parent / name) == expected
    cmd[0] = str(compiler)
    cmd[cmd.index('--output-dir') + 1] = str(dest / 'candidate')
    (dest/'command.json').write_text(json.dumps(cmd, indent=2)+'\n')
    start = time.monotonic()
    with (dest/'stdout.log').open('w') as out, (dest/'stderr.log').open('w') as err:
        result = subprocess.run(cmd, stdout=out, stderr=err, timeout=3600)
    report = dict(index=index, case=case, compiler_sha256=compiler_sha,
                  command=cmd, input_hashes=inputs, seconds=round(time.monotonic()-start, 3),
                  returncode=result.returncode, stderr_tail=(dest/'stderr.log').read_text()[-4000:])
    if not result.returncode:
        products, error = complete_files(dest / 'candidate', case['platform'])
        report.update(products=products, output_error=error)
    (dest/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    print(index, compiler_sha[:12], result.returncode, report['stderr_tail'][-900:], flush=True)


with ThreadPoolExecutor(max_workers=2) as pool:
    list(pool.map(replay, map(int, sys.argv[1:])))

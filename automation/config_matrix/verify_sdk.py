#!/usr/bin/env python3
"""Check published matrix products against the actual FireSim C++ driver headers.

This creates a sidecar verification epoch; it never rewrites compiler receipts.
Re-running checks new rows and revalidates the immutable inputs of cached checks.
An in-progress sweep's finished rows can be verified without claiming completion.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def constructors(annotations):
    return collections.Counter(json.dumps((x['widgetClass'], x.get('widgetConstructorKey')), sort_keys=True)
                               for x in annotations if 'widgetClass' in x)


def verify(results, output, probe):
    results, output, probe = results.resolve(), output.resolve(), probe.resolve()
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for receipt in sorted(results.glob('rows/*/result.json')):
        row = json.loads(receipt.read_text())
        if row['status'] != 'compiled':
            continue
        source, candidate = Path(row['input_dir']), receipt.parent / 'candidate'
        checks = {str(receipt): digest(receipt), str(probe): digest(probe)}
        compiler = Path(row['command'][0])
        assert digest(compiler) == row['compiler_sha256'], 'Pinned compiler changed'
        checks[str(compiler)] = row['compiler_sha256']
        for path, sha in [(source / p, h) for p, h in row['inputs'].items()] + [
                (candidate / p, h) for p, h in row['products'].items()]:
            assert digest(path) == sha, 'Changed published product: ' + str(path)
            checks[str(path)] = sha
        before = json.loads((source / 'FireSim.anno.json').read_text())
        after = json.loads((candidate / 'post-bridge-extraction-all.json').read_text())
        assert not (constructors(before) - constructors(after)), 'Original bridge constructor lost'
        origins = json.loads((candidate / 'FireSim-generated.memory-origins.json').read_text())
        binding = origins['binding']
        with (candidate / 'FireSim-generated.sv').open('rb') as stream:
            assert hashlib.sha256(stream.read(binding['bytes'])).hexdigest() == binding['sha256']
        directory = output / row['row_id']
        final = directory / 'result.json'
        if final.exists():
            prior = json.loads(final.read_text())
            assert prior['compiler_receipt_sha256'] == checks[str(receipt)]
            assert prior['source_probe_sha256'] == checks[str(probe)]
            assert all(digest(p) == h for p, h in prior['input_sha256'].items())
            assert prior['returncode'] == 0
            rows.append(prior)
            continue
        directory.mkdir(exist_ok=False)
        cpp = directory / 'probe.cpp'
        cpp.write_bytes(probe.read_bytes())
        dep = directory / 'probe.d'
        command = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep),
                   '-MT', 'runtime-check', '-I' + str(candidate),
                   '-I' + str(ROOT / 'sims/firesim/sim/midas/src/main/cc'),
                   '-I' + str(ROOT / 'generators/firechip/bridgestubs/src/main/cc'),
                   '-I' + str(ROOT / '.conda-env/include'), str(cpp)]
        run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        (directory / 'compile.log').write_text(run.stdout + run.stderr)
        if run.returncode == 0:
            deps = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
            checks.update({str(Path(p).resolve()): digest(p) for p in deps})
        result = {'row_id': row['row_id'], 'target': row['target'], 'platform': row['platform'],
                  'settings': row['settings'], 'compiler_sha256': row['compiler_sha256'],
                  'frontend_sha256': row['frontend_sha256'], 'command': command,
                  'returncode': run.returncode, 'compiler_receipt_sha256': checks[str(receipt)],
                  'source_probe_sha256': checks[str(probe)], 'input_sha256': checks,
                  'original_bridge_constructors_retained': True, 'memory_origins_bound_to_rtl': True}
        assert all(digest(p) == h for p, h in checks.items()), 'Input changed during SDK check'
        write(final, result)
        rows.append(result)
        print(row['target'], row['platform'], 'SDK', run.returncode, flush=True)
        assert run.returncode == 0, run.stderr
    summary = results / 'summary.json'
    native = json.loads(summary.read_text()) if summary.exists() else None
    selection_complete = bool(native and native['selection_complete'])
    expected = native['planned_rows'] if native else None
    complete = selection_complete and expected == len(rows)
    record = {'status': 'passed', 'verified_rows': len(rows),
              'verification_tool_sha256': digest(__file__),
              'selection_complete': complete, 'planned_rows': expected,
              'scope': 'SDK compilation, source bridge constructor retention, RTL memory-origin binding, and input/product hashes for finished successful rows. Native failures and pending rows remain unresolved.',
              'compiler_epochs': sorted({r['compiler_sha256'] for r in rows}),
              'frontend_epochs': sorted({r['frontend_sha256'] for r in rows}),
              'rows': [r['row_id'] for r in rows], 'full_matrix_complete': False}
    write(output / 'verification.json', record)
    print('SDK sidecar:', len(rows), 'verified;', 'selection complete' if complete else 'partial selection', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--probe', type=Path, required=True)
    args = parser.parse_args()
    verify(args.results, args.output, args.probe)

"""Recompile the original FIRRTL inputs for the selected regression cases."""
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

out = Path(__file__).resolve().parent
root = out.parents[3]
queue = out.parent / 'queue'
work = out / 'verification'
work.mkdir(exist_ok=True)
sys.path[:0] = [str(root / 'automation/config_matrix')]
from audit_diverse_activation import TACIT, SPI_LABEL
from memory_activation import audit as audit_memory
from matrix import complete_files

build = root / '.local/goldengate-circt-tests/goldengate-circt'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, result):
    with path.open('w') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


sha = digest(build)
compiler = work / ('goldengate-circt-' + sha)
if not compiler.exists():
    shutil.copy2(build, compiler)

index = defaultdict(list)
for p in queue.glob('inventory-*/rows/*/result.json'):
    r = json.loads(p.read_text())
    if r.get('command'):
        index[p.parent.parent.parent, r.get('target'), r.get('platform')].append(r)
starts = {r['case_id']: r['command'] for r in
          map(json.loads, (queue / 'results.jsonl').read_text().splitlines())
          if r['event'] == 'started'}


def activation(case, candidate, profile):
    settings = case['settings']
    results = {}
    for axis in ('counter', 'asserts', 'prints', 'memory', 'ram', 'threading', 'ila'):
        if settings.get(axis) and settings[axis] not in profile.split('_'):
            # ILA values contain underscores, so match on full option boundaries.
            if '_' + settings[axis] + '_' not in '_' + profile + '_':
                raise ValueError(f'{axis} missing from effective compiler profile')
    if settings.get('memory'):
        results['memory'] = audit_memory(candidate, settings['memory'], True)
    if settings.get('counter'):
        target = case['target']
        if target in TACIT:
            labels = [row['label'] for row in TACIT[target]['selected_event_annotations']]
        elif 'SmallSPIFlashRocketConfig' in target:
            labels = [SPI_LABEL]
        else:
            return dict(results, counter='requires_original_event_selection')
        annotations = json.loads((candidate / 'post-debug-synthesis-all.json').read_text())
        if settings['counter'] == 'WithAutoCounter':
            emitted = [event['label'] for row in annotations
                       if row.get('widgetClass') == 'midas.widgets.AutoCounterBridgeModule'
                       for event in row['widgetConstructorKey']['eventMetadata']]
            missing = [l for l in labels if not any(e == l or e.endswith('_' + l) for e in emitted)]
        else:
            emitted = [port['format'] for row in annotations
                       if row.get('widgetClass') == 'midas.widgets.PrintBridgeModule'
                       for port in row['widgetConstructorKey']['printPorts']]
            missing = [l for l in labels if not any('[AutoCounter] ' + l + ': %d' in e for e in emitted)]
        results['counter'] = {'expected_labels': labels, 'missing_labels': missing}
        if missing:
            raise ValueError(f'missing original counter events: {missing}')
    return results


def verify(row):
    i = row['original_index']
    case, flag = row['case'], row['native_flag']
    settings = {k: v for k, v in case['settings'].items()
                if k not in ('host_id_reuse', 'control_address_bits')}
    start_command = starts[row['case_id']]
    original_output = Path(start_command[start_command.index('--output') + 1])
    possible = [r for r in index[original_output, case['target'], case['platform']]
                if r.get('settings') == settings and not r.get('compiler_parameter_values')]
    if not possible:
        raise ValueError(f'Case {i} has no original native command')
    if len(possible) != 1:
        raise ValueError(f'Case {i} has ambiguous original native commands')
    r = possible[0]
    cmd = list(r['command'])
    source = Path(r['input_dir'])
    for filename, expected in r['inputs'].items():
        if digest(source / filename) != expected:
            raise ValueError(f'Case {i} input changed: {filename}')
    dest = work / f'case-{i}'
    dest.mkdir(exist_ok=False)
    candidate = dest / 'candidate'
    cmd[0] = str(compiler)
    cmd[cmd.index('--output-dir') + 1] = str(candidate)
    if flag:
        cmd.append(flag)
    if '--compile-baseline' not in cmd:
        raise ValueError(f'Case {i} does not use the native baseline compiler')
    save(dest / 'command.json', cmd)
    start = time.monotonic()
    with (dest / 'stdout.log').open('w') as output, (dest / 'stderr.log').open('w') as errors:
        try:
            code = subprocess.run(cmd, stdout=output, stderr=errors, timeout=2400).returncode
        except subprocess.TimeoutExpired:
            code = 124
    result = dict(index=i, phase=row['phase'], case_id=row['case_id'], compiler_sha256=sha, command=cmd,
                  returncode=code, seconds=round(time.monotonic() - start, 3),
                  stderr_tail=(dest / 'stderr.log').read_text()[-4000:])
    if code == 0:
        try:
            profile = cmd[cmd.index('--platform-config') + 1]
            result['activation'] = activation(case, candidate, profile)
        except (ValueError, KeyError, OSError, AssertionError) as error:
            result['activation_error'] = str(error)
        result['products'], output_error = complete_files(candidate, case['platform'])
        if output_error:
            result['activation_error'] = output_error
        save(dest / 'result.json', result)
        if not result.get('activation_error'):
            shutil.rmtree(candidate)
            result['candidate_removed'] = True
    save(dest / 'result.json', result)
    print(i, case['platform'], code, result.get('activation_error', ''), result['stderr_tail'][-350:], flush=True)


requested = {int(s) for s in sys.argv[1:]}
rows = [r for r in map(json.loads, (out / 'all-followup-cases.jsonl').read_text().splitlines())
        if r.get('original_index') in requested or (not requested and r['phase'] in
                                                   ('threaded_dedup_gate', 'independent_design_control'))]
with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get("FSIM_VERIFY_JOBS", "3"))) as pool:
    for future in concurrent.futures.as_completed([pool.submit(verify, r) for r in rows]):
        try:
            future.result()
        except Exception as error:
            print('Replay error:', repr(error), flush=True)

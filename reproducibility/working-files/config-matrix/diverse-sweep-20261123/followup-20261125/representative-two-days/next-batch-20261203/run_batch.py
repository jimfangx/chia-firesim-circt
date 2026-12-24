#!/usr/bin/env python3
"""Run and audit the prepared two-day FireSim CIRCT follow-up batch."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[6]
BATCH = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from automation.config_matrix.host_memory_preflight import baseline_over_capacity

BASE = BATCH.parent
PLAN = BATCH / 'cases.jsonl'
SUMMARY = BATCH / 'summary.json'
OUT = BATCH / 'run'
LEDGER = OUT / 'ledger.jsonl'
LOCK = OUT / 'runner.lock'
WALL_LIMIT = 48 * 60 * 60


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def record(stream, data):
    stream.write(json.dumps(data, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def load(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s]


def replace_arg(argv, key, value):
    argv = list(argv)
    argv[argv.index(key) + 1] = str(value)
    return argv


def native_capacity_exclusion(row):
    argv = row['argv']
    pins = row.get('prerequisite_evidence', {}).get('classified_input', {}).get('sha256', {})
    if not pins or '--annotation-file' not in argv:
        return None
    fir = Path(argv[1])
    annotation = Path(argv[argv.index('--annotation-file') + 1])
    evidence = baseline_over_capacity(argv, annotation)
    if evidence is None or any(digest(path) != pins.get(path.name) for path in (fir, annotation)):
        return None
    return dict(evidence, input_sha256=pins)


def private_output(row):
    argv = row['argv']
    inventory = Path(argv[argv.index('--inventory') + 1])
    source_output = Path(argv[argv.index('--output') + 1])
    key = digest(inventory)
    destination = OUT / 'chipyard' / key
    destination.mkdir(parents=True, exist_ok=True)
    # Preserve frontend-elaboration savings while isolating fresh compiler rows
    # from the prior batch's receipts and cleaned candidate directories.
    source_inputs = source_output / 'inputs'
    destination_inputs = destination / 'inputs'
    if source_inputs.is_dir() and not destination_inputs.exists():
        shutil.copytree(source_inputs, destination_inputs, copy_function=os.link)
    return destination


def verify_chipyard(row, compiler_hash, argv=None):
    from automation.config_matrix.matrix import complete_files
    case = row['case']
    argv = row['argv'] if argv is None else argv
    output = Path(argv[argv.index('--output') + 1])
    found = []
    for receipt_path in output.glob('rows/*/result.json'):
        try:
            result = json.loads(receipt_path.read_text())
        except (OSError, ValueError):
            continue
        if (result.get('target') == case['target'] and
                result.get('platform') == case['platform'] and
                result.get('settings') == case['settings'] and
                result.get('compiler_sha256') == compiler_hash):
            found.append((receipt_path, result))
    if len(found) != 1:
        return None, f'expected one matching compiler receipt, found {len(found)}'
    receipt_path, result = found[0]
    if result.get('status') != 'compiled' or result.get('returncode') != 0:
        return {'receipt': str(receipt_path), 'native_status': result.get('status'),
                'returncode': result.get('returncode')}, result.get('output_error') or result.get('reason') or 'compiler receipt is not successful'
    candidate = receipt_path.parent / 'candidate'
    products, error = complete_files(candidate, case['platform'])
    if error:
        return {'receipt': str(receipt_path), 'native_status': result.get('status')}, error
    if products != result.get('products'):
        return {'receipt': str(receipt_path), 'native_status': result.get('status')}, 'product digest map differs from compiler receipt'
    shutil.rmtree(candidate)
    return {'receipt': str(receipt_path), 'native_status': 'compiled',
            'products': products, 'products_removed_after_audit': True}, None


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    lock_stream = LOCK.open('w')
    try:
        fcntl.flock(lock_stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit('Another next-batch runner holds the lock')

    summary = json.loads(SUMMARY.read_text())
    compiler = ROOT / '.local/config-matrix/diverse-sweep-20261123/followup-20261125/bridge-verification/goldengate-circt-6355bf8ad13618cb7ded79f448d377846dbefd64f1d52964a9595941c2eedc35'
    compiler_hash = summary.get('compiler_sha256', '6355bf8ad13618cb7ded79f448d377846dbefd64f1d52964a9595941c2eedc35')
    if not compiler.is_file() or digest(compiler) != compiler_hash:
        raise RuntimeError('Pinned CIRCT compiler is missing or its digest changed')
    plan_hash = digest(PLAN)
    rows = load(PLAN)
    if len(rows) != summary['case_count'] or [r.get('next_batch_index') for r in rows] != list(range(len(rows))):
        raise RuntimeError('Manifest count or sequential batch indexes do not match summary')
    if any(r.get('argv') is None or r.get('case', {}).get('platform') == 'vitis' for r in rows):
        raise RuntimeError('Manifest contains a malformed or excluded platform row')
    existing = load(LEDGER) if LEDGER.exists() else []
    terminals = {e['index']: e for e in existing if e.get('event') == 'terminal'}
    if any(e.get('event') == 'batch_started' and e.get('plan_sha256') != plan_hash for e in existing):
        raise RuntimeError('Ledger belongs to a different manifest')
    # Each process resume gets a fresh 48-hour active wall window. This avoids
    # charging downtime after a wrapper crash against the compiler runtime.
    start_time = time.time()

    with LEDGER.open('a') as journal:
        if not any(e.get('event') == 'batch_started' for e in existing):
            record(journal, {'event': 'batch_started', 'time': start_time,
                             'wall_limit_seconds': WALL_LIMIT, 'plan_sha256': plan_hash,
                             'compiler_sha256': compiler_hash, 'case_count': len(rows),
                             'runner': str(Path(__file__).resolve())})
        record(journal, {'event': 'runner_resumed' if existing else 'runner_started',
                         'time': start_time, 'wall_limit_seconds': WALL_LIMIT,
                         'completed': len(terminals)})
        latest_failure_workspace = None
        for index, row in enumerate(rows):
            if index in terminals:
                continue
            elapsed = time.time() - start_time
            remaining = WALL_LIMIT - elapsed
            if remaining <= 0:
                record(journal, {'event': 'batch_stopped', 'reason': '48_hour_wall_limit',
                                 'elapsed_seconds': elapsed, 'time': time.time()})
                break
            argv = list(row['argv'])
            is_chipyard = row.get('execution') == 'chipyard_matrix'
            exclusion = native_capacity_exclusion(row) if row.get('execution') == 'native_pinned_input' else None
            if exclusion:
                terminal = {'event': 'terminal', 'index': index, 'case_id': row['case']['target'],
                            'platform': row['case']['platform'], 'batch_stage': row['batch_stage'],
                            'status': 'platform_capacity_incompatible', 'time': time.time(),
                            'capacity_evidence': exclusion}
                record(journal, terminal)
                terminals[index] = terminal
                continue
            if is_chipyard:
                output = private_output(row)
                argv = replace_arg(argv, '--output', output)
                case_timeout = min(int(remaining), max(1200, int(row.get('estimate_seconds', 600) * 3 + 600)))
                failure_workspace = None
            else:
                output = OUT / 'native' / f"case-{index:05d}"
                argv = replace_arg(argv, '--output-dir', output)
                case_timeout = min(int(remaining), max(1800, int(row.get('estimate_seconds', 600) * 3 + 600)))
                failure_workspace = output
            log = OUT / f'case-{index:05d}.log'
            started = time.time()
            record(journal, {'event': 'started', 'index': index, 'case_id': row['case'].get('target'),
                             'platform': row['case'].get('platform'), 'phase': row.get('phase'),
                             'batch_stage': row.get('batch_stage'), 'time': started,
                             'timeout_seconds': case_timeout, 'argv': argv, 'log': str(log)})
            with log.open('w') as stream:
                process = subprocess.Popen(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                                           start_new_session=True)
                try:
                    code = process.wait(timeout=case_timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                    code = 124
            terminal = {'event': 'terminal', 'index': index, 'case_id': row['case'].get('target'),
                        'platform': row['case'].get('platform'), 'phase': row.get('phase'),
                        'batch_stage': row.get('batch_stage'), 'returncode': code,
                        'elapsed_seconds': round(time.time() - started, 3), 'time': time.time(),
                        'log': str(log), 'status': 'failed' if code else 'compiled'}
            detail = error = None
            if is_chipyard:
                detail, error = verify_chipyard(row, compiler_hash, argv)
                if code == 0 and error is None:
                    terminal['status'] = 'audited'
                else:
                    terminal['status'] = 'failed'
            elif code == 0:
                from automation.config_matrix.matrix import complete_files
                products, error = complete_files(failure_workspace, row['case']['platform'])
                if error is None:
                    terminal.update(status='audited', products=products,
                                    output_removed_after_audit=True)
                    shutil.rmtree(failure_workspace)
                else:
                    detail = {'products': products}
            terminal['audit'] = detail
            terminal['diagnostic'] = error
            if terminal['status'] == 'failed':
                if failure_workspace is not None and failure_workspace.exists():
                    if latest_failure_workspace and latest_failure_workspace.exists():
                        shutil.rmtree(latest_failure_workspace)
                    latest_failure_workspace = failure_workspace
                record(journal, terminal)
                terminals[index] = terminal
                continue
            record(journal, terminal)
            terminals[index] = terminal
            if (len(terminals) % 10) == 0 or index == 0:
                record(journal, {'event': 'progress', 'completed': len(terminals),
                                 'total': len(rows), 'elapsed_seconds': round(time.time() - start_time, 2),
                                 'time': time.time()})
        record(journal, {'event': 'batch_progress', 'completed': len(terminals),
                         'audited': sum(e.get('status') == 'audited' for e in terminals.values()),
                         'failed': sum(e.get('status') == 'failed' for e in terminals.values()),
                         'capacity_exclusions': sum(e.get('status') == 'platform_capacity_incompatible'
                                                    for e in terminals.values()),
                         'total': len(rows), 'elapsed_seconds': round(time.time() - start_time, 2),
                         'time': time.time()})


if __name__ == '__main__':
    run()

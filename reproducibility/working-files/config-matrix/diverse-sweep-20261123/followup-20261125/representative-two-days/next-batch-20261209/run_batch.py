#!/usr/bin/env python3
"""Run the pinned pre-Vivado manifest and keep an append-only evidence ledger."""
import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import time

BATCH = Path(__file__).resolve().parent
ROOT = BATCH.parents[5]
RUN = BATCH / 'run'
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
sys.path.insert(0, str(ROOT / 'sims/firesim/sim/goldengate-circt/test/Transforms'))
import matrix
from audit_outputs import audit_case, require


def preflight():
    summary = json.loads((BATCH / 'summary.json').read_text())
    manifest = BATCH / 'cases.jsonl'
    require(matrix.digest(manifest) == summary['manifest_sha256'], 'Manifest pin mismatch')
    with manifest.open() as stream:
        rows = [json.loads(line) for line in stream]
    require(len(rows) == summary['case_count'], 'Manifest row count differs')
    require(matrix.digest(summary['compiler']) == summary['compiler_sha256'], 'Compiler pin mismatch')
    checked = set()
    recipes = set()
    for index, row in enumerate(rows):
        meta = row['prerequisite_evidence']
        inputs = RUN / 'inputs' / meta['input_key']
        output = RUN / f'case-{index:05d}' / 'candidate'
        require(row['next_batch_index'] == index, 'Out-of-order case index')
        require(row['case']['platform'] in summary['platforms'] and row['case']['platform'] != 'vitis',
                f'Unexpected platform for case {index}')
        require(row['compiler_sha256'] == summary['compiler_sha256'], 'Row compiler pin mismatch')
        identity = row['case'].copy()
        identity.pop('variant')
        if not row['audit']['nic_widgets']:
            identity['settings'] = {k:v for k,v in identity['settings'].items() if k != 'nic_mode'}
        key = json.dumps(identity,sort_keys=True)
        require(key not in recipes, f'Duplicate case {index}')
        recipes.add(key)
        command = [summary['compiler'],str(inputs/'FireSim.fir'),'--annotation-file',str(inputs/'FireSim.anno.json'),
                   '--output-dir',str(output),'--compile-baseline','--platform-config',row['effective_profile'],
                   '--nic-mode='+row['case']['settings']['nic_mode'],'--output-filename-base','FireSim-generated']
        if reuse := row['audit']['host_id_reuse']:
            command.append(f"--host-memory-id-reuse={reuse['id_bits']},{reuse['max_flight']}")
        require(command == row['argv'], f'Unexpected invocation in case {index}')
        pins = {**meta['input_sha256'], 'result.json': meta['input_receipt_sha256']}
        for name, expected in pins.items():
            path = inputs / name
            if (path,expected) not in checked:
                require(matrix.digest(path) == expected, f'Input pin mismatch: {path}')
                checked.add((path,expected))
    return summary, rows


def record(stream, event, **data):
    stream.write(json.dumps(dict(event=event,time=time.time(),**data),separators=(',',':'))+'\n')
    stream.flush()
    os.fsync(stream.fileno())


def run(summary, rows):
    journal = RUN / 'ledger.jsonl'
    events = []
    if journal.exists():
        with journal.open() as stream:
            events = [json.loads(line) for line in stream]
    terminals = {e['index']: e for e in events if e['event']=='terminal'}
    begins = [e for e in events if e['event']=='batch_started']
    require(all(e['manifest_sha256'] == summary['manifest_sha256'] for e in begins),
            'Ledger contains results from a different manifest')
    windows = [e for e in events if e['event'] in ('batch_started', 'batch_resumed')]
    window_start = windows[-1]['time'] if windows else time.time()
    if windows and any(index not in terminals for index in range(len(rows))):
        window_start = time.time()
        with journal.open('a') as stream:
            record(stream,'batch_resumed',manifest_sha256=summary['manifest_sha256'],
                   prior_completed=len(terminals),wall_budget_seconds=summary['wall_budget_seconds'])
    deadline = window_start + summary['wall_budget_seconds']
    failed = [i for i,e in terminals.items() if e['status'] == 'failed']
    latest_failure = max(failed, default=None)
    env = os.environ.copy()
    env['RISCV'] = str(ROOT / '.conda-env/riscv-tools')
    env['PATH'] = f"{ROOT / '.conda-env/bin'}:{env['RISCV']}/bin:" + env.get('PATH','')
    with journal.open('a') as stream:
        if not begins:
            record(stream,'batch_started',manifest_sha256=summary['manifest_sha256'],case_count=len(rows))
        for index,row in enumerate(rows):
            work = RUN / f'case-{index:05d}'
            candidate = work / 'candidate'
            if index in terminals:
                if index != latest_failure and candidate.is_dir():
                    shutil.rmtree(candidate)
                continue
            budget = int(deadline-time.time())-3
            if budget <= 0:
                record(stream,'wall_limit')
                break
            timeout = min(budget, max(900, 4 * row['estimate_seconds']))
            work.mkdir(exist_ok=True)
            if candidate.is_dir():
                shutil.rmtree(candidate)
            record(stream,'started',index=index,case=row['case'],stage=row['batch_stage'],timeout_seconds=timeout)
            receipt = matrix.execute(row['argv'], work, timeout, env)
            failure = None
            evidence = None
            if receipt['returncode'] == 0:
                try:
                    evidence = audit_case(row,candidate)
                except (AssertionError, OSError, ValueError, KeyError) as error:
                    failure = f'{type(error).__name__}: {error}'
            else:
                failure = 'Compiler timed out' if receipt['timeout'] else 'Compiler returned an error'
            terminal = dict(index=index,case=row['case'],stage=row['batch_stage'],
                            status='failed' if failure else 'audited',diagnostic=failure,elapsed_seconds=receipt['seconds'],
                            compiler=receipt,audit=evidence,failure_workspace=str(candidate) if failure else None)
            record(stream,'terminal',**terminal)
            terminals[index] = terminal
            if failure:
                if latest_failure is not None:
                    previous = RUN / f'case-{latest_failure:05d}' / 'candidate'
                    if previous.is_dir():
                        shutil.rmtree(previous)
                latest_failure = index
            elif candidate.is_dir():
                shutil.rmtree(candidate)
        record(stream,'batch_progress',completed=len(terminals),total=len(rows),
               counts=Counter(e['status'] for e in terminals.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Validate manifest and cached inputs without compiling')
    args = parser.parse_args()
    summary, rows = preflight()
    if args.check:
        print(f"Validated {len(rows)} case commands and their pinned compiler and inputs")
        return
    with (RUN / 'runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(summary,rows)


if __name__ == '__main__':
    main()

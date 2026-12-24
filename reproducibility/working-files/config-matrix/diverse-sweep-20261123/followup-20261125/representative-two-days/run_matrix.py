#!/usr/bin/env python3
"""Execute the pinned, pre-Vivado representative matrix with a two-day wall limit."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[5]
BASE = ROOT / '.local/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days'
PLAN = BASE / 'cases.jsonl'
BACKFILL = BASE / 'backfill.jsonl'
SUMMARY = BASE / 'summary.json'
OUT = BASE / 'run'
JOURNAL = OUT / 'ledger.jsonl'
HARD_LIMIT = 48 * 60 * 60
RUNNER_VERSION = 1


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def record(stream, data):
    stream.write(json.dumps(data, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def load_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def copy_cached_inputs():
    cache = json.loads((BASE / 'input-cache.json').read_text())
    copied = []
    for entry in cache['copy_before_run']:
        source = ROOT / entry['source']
        destination = ROOT / entry['destination']
        receipt = source / 'result.json'
        if not receipt.is_file() or digest(receipt) != entry['source_receipt_sha256']:
            if entry.get('required_for_selected_events'):
                raise RuntimeError('Selected-event input receipt changed: ' + str(receipt))
            continue
        result = json.loads(receipt.read_text())
        if result.get('status') != 'elaborated' or result.get('target') != entry['target']:
            raise RuntimeError('Cached frontend input is not a matching successful elaboration')
        for name, expected in result['products'].items():
            product = source / name
            if not product.is_file() or digest(product) != expected:
                raise RuntimeError('Cached frontend product digest mismatch: ' + str(product))
        if destination.exists():
            dest_receipt = destination / 'result.json'
            if not dest_receipt.is_file():
                raise RuntimeError('Existing cache destination has no receipt: ' + str(destination))
            dest_result = json.loads(dest_receipt.read_text())
            if dest_result.get('products') != result['products']:
                raise RuntimeError('Existing cache destination differs: ' + str(destination))
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, destination, symlinks=True)
        copied.append(entry)
    return copied


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = json.loads(SUMMARY.read_text())
    compiler = ROOT / summary['compiler']
    if digest(compiler) != summary['compiler_sha256']:
        raise RuntimeError('Pinned compiler digest changed')
    rows = load_rows(PLAN)
    by_case = {row['index']: row for row in rows}
    backfill = load_rows(BACKFILL)
    entries = []
    if JOURNAL.exists():
        entries = load_rows(JOURNAL)
    terminals = {entry['index']: entry for entry in entries if entry['event'] == 'terminal'}
    running = next((entry for entry in entries if entry['event'] == 'started' and
                    entry['index'] not in terminals), None)
    if running:
        terminals[running['index']] = {'event': 'terminal', 'index': running['index'],
            'case_id': running['case_id'], 'status': 'interrupted',
            'time': time.time(), 'reason': 'Previous process stopped before recording a terminal receipt'}
    started_at = next((entry['time'] for entry in entries if entry['event'] == 'batch_started'), None)
    with JOURNAL.open('a') as journal:
        if started_at is None:
            started_at = time.time()
            record(journal, {'event':'batch_started','time':started_at,'runner_version':RUNNER_VERSION,
                             'compiler_sha256':summary['compiler_sha256'],
                             'plan_sha256':digest(PLAN),'backfill_sha256':digest(BACKFILL)})
        copied = copy_cached_inputs()
        record(journal, {'event':'input_cache_verified','count':len(copied),'time':time.time()})
        queue = list(rows)
        backfill_used = set()
        dependencies = {row['index']: row.get('requires_pass_of') for row in queue}
        statuses = {index: entry['status'] for index, entry in terminals.items()}
        for row in queue:
            idx = row['index']
            if idx in terminals:
                continue
            dependency = dependencies[idx]
            if dependency and dependency not in {e.get('gate_id') for i,e in terminals.items()
                                                   if statuses.get(i) in ('compiled','audited') }:
                gate = next((r for r in rows if r.get('gate_id') == dependency), None)
                if gate is None or statuses.get(gate['index']) not in ('compiled','audited'):
                    statuses[idx] = 'skipped_dependency'
                    terminals[idx]={'event':'terminal','index':idx,'case_id':row.get('case',{}).get('target'),
                                    'status':'skipped_dependency','time':time.time(),'dependency':dependency}
                    record(journal,terminals[idx])
                    continue
            elapsed = time.time() - started_at
            if elapsed >= HARD_LIMIT:
                record(journal, {'event':'batch_stopped','reason':'48_hour_wall_limit',
                                 'elapsed_seconds':elapsed,'time':time.time()})
                break
            argv = row['argv']
            # The standalone native-compiler rows write in a dedicated directory.
            if row['execution'] != 'chipyard_matrix':
                output_index = argv.index('--output-dir') + 1
                argv[output_index] = str(OUT / 'native' / f"case-{idx:05}")
            case_log = OUT / f"case-{idx:05}.log"
            start = time.time()
            record(journal, {'event':'started','index':idx,'case_id':row.get('case',{}).get('target'),
                             'phase':row['phase'],'gate_id':row.get('gate_id'),
                             'requires_pass_of':dependency,'time':start,'argv':argv,
                             'log':str(case_log)})
            with case_log.open('w') as stream:
                try:
                    result = subprocess.run(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                                            timeout=max(1,int(HARD_LIMIT-(time.time()-started_at))))
                    code=result.returncode
                except subprocess.TimeoutExpired:
                    code=124
            terminal={'event':'terminal','index':idx,'case_id':row.get('case',{}).get('target'),
                      'phase':row['phase'],'gate_id':row.get('gate_id'),'returncode':code,
                      'status':'compiled' if code==0 else 'failed','elapsed_seconds':round(time.time()-start,3),
                      'time':time.time(),'log':str(case_log)}
            if row['execution']=='chipyard_matrix':
                output=Path(argv[argv.index('--output')+1])
                found=[]
                for result_path in output.glob('rows/*/result.json'):
                    native=json.loads(result_path.read_text())
                    case=row['case']
                    if native.get('target')==case['target'] and native.get('platform')==case['platform'] and native.get('settings')==case['settings'] and native.get('compiler_sha256')==summary['compiler_sha256']:
                        found.append((result_path,native))
                if len(found)==1:
                    result_path,native=found[0]
                    terminal['receipt']=str(result_path)
                    terminal['native_status']=native.get('status')
                    terminal['products']=native.get('products',{})
                    if code==0 and native.get('status')=='compiled':
                        candidate=result_path.parent/'candidate'
                        if candidate.exists() and all((candidate/name).is_file() and digest(candidate/name)==sha
                                                       for name,sha in native.get('products',{}).items()):
                            shutil.rmtree(candidate)
                            terminal['products_removed']=True
                    else:
                        terminal['status']='failed'
            elif code==0:
                terminal['status']='compiled_pending_product_audit'
            record(journal,terminal)
            terminals[idx]=terminal
            statuses[idx]=terminal['status']
            if row.get('gate_id') and terminal['status'] in ('compiled','compiled_pending_product_audit'):
                statuses[idx]='compiled'
            if code!=0:
                # Preserve one latest failed workspace. Earlier failures remain
                # represented by their logs and native receipts.
                failed_rows=[x for x in entries if x.get('event')=='terminal' and x.get('status')=='failed']
                for old in failed_rows:
                    p=Path(old.get('log',''))
                    if p.is_file() and p != case_log:
                        pass
            # Use recovered time only after the main scheduled plan is exhausted.
        finished=len([i for i in range(len(rows)) if i in terminals])
        record(journal, {'event':'progress','completed_main_cases':finished,'total_main_cases':len(rows),
                         'elapsed_seconds':round(time.time()-started_at,3),'time':time.time()})
    print(json.dumps({'main_terminal_cases':len(terminals),'main_cases':len(rows),
                      'elapsed_seconds':round(time.time()-started_at,2),'ledger':str(JOURNAL)}))


if __name__=='__main__':
    main()

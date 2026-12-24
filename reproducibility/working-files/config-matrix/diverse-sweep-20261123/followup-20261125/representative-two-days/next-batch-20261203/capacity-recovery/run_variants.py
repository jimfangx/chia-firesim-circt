#!/usr/bin/env python3
"""Qualify explicit target-memory variants of the eleven failed native rows."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import time

OUT = Path(__file__).resolve().parent
BATCH = OUT.parent
ROOT = OUT.parents[6]
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

GIB = 1 << 30
FRAGMENTS = {1: 'WithOneGiBMemory', 8: 'WithEightGiBMemory'}
SOURCE = ROOT / 'automation/config_matrix/reference/HostMemoryCapacityConfigs.scala'
LEDGER = OUT / 'ledger.jsonl'


def events(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def append(event):
    with LEDGER.open('a') as stream:
        stream.write(json.dumps(dict(event, time=time.time()), sort_keys=True) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def capacity(anno):
    layout = {}
    for row in json.loads(anno.read_text()):
        if row.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel':
            key = row['widgetConstructorKey']
            layout[row['target']] = (key['memoryRegionName'], key['axi4Edge']['address'])
    regions = {}
    for region, addresses in layout.values():
        lo, hi = regions.get(region, (1 << 62, -1))
        regions[region] = (min(lo, *(a['base'] for a in addresses)),
                           max(hi, *(a['base'] | a['mask'] for a in addresses)))
    return sum((hi - lo + 4096) // 4096 * 4096 for lo, hi in regions.values()), layout


def replace(argv, flag, value):
    argv[argv.index(flag) + 1] = str(value)


def run_case(index, case, original, witnesses, compiler_sha, env):
    name = 'case-%05d' % index
    work = OUT / name
    if work.exists():
        # Earlier interrupted output cannot contribute to this attempt.
        work = OUT / (name + '-' + str(time.time_ns()))
    identity = dict(index=index, target=case['case']['target'], platform=case['case']['platform'])
    try:
        finish = run_variant(work, case, original, witnesses, compiler_sha, env)
    except Exception as err:
        finish = dict(status='failed', diagnostic=str(err))
    return dict(identity, **finish), work


def run_variant(work, case, original, witnesses, compiler_sha, env):
    argv = case['argv'].copy()
    fir, anno = map(Path, (argv[1], argv[argv.index('--annotation-file') + 1]))
    classified = case['prerequisite_evidence']['classified_input']
    pins = classified['sha256']
    for path in (fir, anno):
        if matrix.digest(path) != pins[path.name]:
            raise ValueError('Original input digest changed: ' + str(path))
    old = json.loads((ROOT / classified['input_receipt']).read_text())
    source_bytes, original_layout = capacity(anno)
    platform = case['case']['platform']
    capacity_gib = {'corigin': 8, 'nitefury': 1}[platform]
    if source_bytes <= capacity_gib * GIB:
        raise ValueError('Original case does not exceed the board capacity')
    config = 'nativecirct.validation.' + FRAGMENTS[capacity_gib]
    env = env.copy()
    cmd = old['command'].copy()
    base = Path(cmd[cmd.index('-cp') + 1])
    classes = OUT / 'classes'
    replace(cmd, '-cp', os.pathsep.join(map(str, (classes, base))))
    inputs = work / 'inputs'
    replace(cmd, '--target-dir', inputs)
    replace(cmd, '--configs', ','.join([config, *old['configs']]))
    with (ROOT / '.local/config-matrix/frontend.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = matrix.execute(cmd, inputs, 900, env)
        if result['returncode']:
            raise ValueError('Elaboration failed: ' + str(inputs / 'stderr.log'))
        snapshots, _ = matrix.snapshot_blackboxes(inputs)
    variant_fir, variant_anno = inputs / fir.name, inputs / anno.name
    variant_bytes, variant_layout = capacity(variant_anno)
    if variant_bytes != capacity_gib * GIB:
        raise ValueError(f'Variant needs {variant_bytes} bytes; expected {capacity_gib * GIB}')
    if {k: v[0] for k, v in original_layout.items()} != {k: v[0] for k, v in variant_layout.items()}:
        raise ValueError('FASED endpoints or shared regions changed')
    for target, (_, addresses) in variant_layout.items():
        if any(not any((a['base'] & ~b['mask']) == b['base'] and
                       (a['mask'] & ~b['mask']) == 0
                       for b in original_layout[target][1]) for a in addresses):
            raise ValueError('Variant maps an address outside its original FASED channel')
    variant_inputs = dict(snapshots)
    for path in (variant_fir, variant_anno):
        variant_inputs[path.name] = matrix.digest(path)
    argv[1] = str(variant_fir)
    replace(argv, '--annotation-file', variant_anno)
    candidate = work / 'candidate'
    replace(argv, '--output-dir', candidate)
    evidence = dict(original_status='platform_capacity_incompatible',
                    original_failure_log=original['log'],
                    original_inputs=pins, original_required_bytes=source_bytes,
                    physical_capacity_bytes=capacity_gib * GIB, original_input_passes=witnesses,
                    variant_configs=[config, *old['configs']], variant_required_bytes=variant_bytes,
                    variant_inputs=variant_inputs, variant_fased_layout=variant_layout,
                    compiler_sha256=compiler_sha, frontend_sha256=matrix.digest(base),
                    fragment_sha256=matrix.digest(SOURCE), elaboration=result)
    matrix.write_json(work / 'variant-input.json', evidence)
    result = matrix.execute(argv, work / 'compile', 3600, env)
    if result['returncode']:
        return dict(evidence, status='compile_failed', compile=result)
    products, error = matrix.complete_files(candidate, platform)
    return dict(evidence, status='audited' if error is None else 'audit_failed',
                diagnostic=error, products=products, compile=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    with (OUT / 'runner.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args.workers)


def run(workers):
    cases = events(BATCH / 'cases.jsonl')
    old = events(BATCH / 'run/ledger.jsonl')
    terminals = {e['index']: e for e in old if e['event'] == 'terminal'}
    failed = [i for i, e in terminals.items() if e['status'] == 'failed']
    if len(failed) != 11:
        raise ValueError('Expected the eleven recorded platform rejections')
    previous = events(LEDGER) if LEDGER.exists() else []
    complete = {e['index']: e for e in previous if e['event'] == 'terminal'}
    compiler = Path(cases[failed[0]]['argv'][0])
    pinned_sha = next(e['compiler_sha256'] for e in old if e['event'] == 'batch_started')
    if matrix.digest(compiler) != pinned_sha or any(Path(cases[i]['argv'][0]) != compiler for i in failed):
        raise ValueError('Compiler pin mismatch')
    if previous and previous[0]['compiler_sha256'] != pinned_sha:
        raise ValueError('Recovery compiler pin mismatch')
    env = dict(os.environ, RISCV=str(ROOT / '.conda-env/riscv-tools'))
    env['PATH'] = os.pathsep.join([str(ROOT / '.conda-env/bin'), env['RISCV'] + '/bin', env['PATH']])
    old_scalac = json.loads((ROOT / '.local/config-matrix/cloned-trace/scalac.json').read_text())['command']
    classes = OUT / 'classes'
    classes.mkdir(exist_ok=True)
    cmd = old_scalac[:old_scalac.index('scala.tools.nsc.Main') + 1]
    base = str(ROOT / '.local/config-matrix/cloned-trace/frontend.jar')
    build = matrix.execute(cmd + ['-classpath', base, '-d', str(classes), str(SOURCE)],
                           OUT / 'scalac', 120, env)
    if build['returncode']:
        raise ValueError('Scala capacity fragment compilation failed: ' + build['stderr_tail'])
    jobs = []
    for i in sorted(failed, key=lambda index: -cases[index]['revised_estimate_seconds']):
        if i in complete:
            continue
        if 'LoadMem allocation exceeds physical host memory capacity' not in Path(terminals[i]['log']).read_text():
            raise ValueError(f'Unclassified failure in case {i}')
        witnesses = [{'index': j, 'platform': e['platform'], 'ledger': str(BATCH / 'run/ledger.jsonl')}
                     for j, e in terminals.items() if e['status'] == 'audited'
                     and cases[j]['execution'] == 'native_pinned_input'
                     and cases[j]['argv'][1:4] == cases[i]['argv'][1:4]
                     and cases[j]['case']['settings'] == cases[i]['case']['settings']]
        if not witnesses:
            raise ValueError(f'No original-input pass for case {i}')
        jobs.append((i, cases[i], terminals[i], witnesses, pinned_sha, env))
    append(dict(event='batch_resumed' if previous else 'batch_started',
                cases=len(jobs), workers=workers, compiler_sha256=pinned_sha))
    latest_failed = None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in as_completed([pool.submit(run_case, *job) for job in jobs]):
            result, work = future.result()
            append(dict(event='terminal', **result))
            if result['status'] == 'audited':
                shutil.rmtree(work)
            else:
                # Retain earlier diagnostics in the ledger before cleanup.
                if latest_failed is not None:
                    shutil.rmtree(latest_failed)
                latest_failed = work if work.exists() else None
    all_results = {e['index']: e for e in events(LEDGER) if e['event'] == 'terminal'}
    append(dict(event='batch_finished', audited=sum(e['status'] == 'audited' for e in all_results.values()),
                failed=sum(e['status'] != 'audited' for e in all_results.values())))


if __name__ == '__main__':
    main()

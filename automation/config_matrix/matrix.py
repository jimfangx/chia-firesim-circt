#!/usr/bin/env python3
"""Inventory named Chipyard/FireSim targets and run a resumable compiler crossbar.

Numeric Config constructors admit unbounded choices. This manifest enumerates
named targets and a declared finite set of compiler settings, not every integer.
Failures and unattempted rows remain coverage gaps; no fallback platform is used.

Typical sequence from the repository root:
  python3 automation/config_matrix/matrix.py inventory --output .local/matrix/catalog
  python3 automation/config_matrix/matrix.py run \
    --inventory .local/matrix/catalog/inventory.json \
    --compiler .local/goldengate-circt-tests/goldengate-circt \
    --output .local/matrix/baseline --baseline
  python3 automation/config_matrix/report.py \
    --inventory .local/matrix/catalog/inventory.json \
    --compiler .local/goldengate-circt-tests/goldengate-circt \
    --results .local/matrix/baseline --output .local/matrix/report

Use --target and --platform to select rows; repeat --axis to select multiple
values. --baseline selects the first value of every axis before --axis overrides.
An unrestricted run traverses the entire declared Cartesian product. Receipts
pin the compiler, frontend, composition and products; --retry-failures retries
failed rows. Reusing a changed artifact fails. Each output directory admits
one runner, while distinct directories may run concurrently. coverage.csv
includes all inventoried targets/platforms and an explicit untested count.

This invokes the native compiler directly. It validates transforms and raw
production collateral; publication, driver linking, RTL lint, bitstreams and
FPGA execution are additional checks, not implied by a compiled row.
"""
import argparse
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
import fcntl
import hashlib
import itertools
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PUBLICATION = ROOT / 'sims/firesim/sim/goldengate-circt/tools/firesim_compile.py'
spec = importlib.util.spec_from_file_location('firesim_publication', PUBLICATION)
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
PLATFORMS = {
    'u200': 'BaseXilinxAlveoU200Config', 'u250': 'BaseXilinxAlveoU250Config',
    'u280': 'BaseXilinxAlveoU280Config', 'vcu118': 'BaseXilinxVCU118Config',
    'f2': 'BaseF2Config', 'f1': 'BaseF1Config',
    'nitefury': 'BaseNitefuryConfig', 'vitis': 'BaseVitisConfig',
    'corigin': 'BaseCorigineMimicTurboGTConfig',
    'v80': 'BaseXilinxAlveoV80Config',
}
INPUT_SCHEMA = 3  # Freeze external RTL in both mirrored annotation handoffs.
AXES = {
    'memory': ['', 'LBP32R32W', 'LBP32R32WLLC4MB', 'FCFS16GBQuadRank',
               'FCFS16GBQuadRankLLC4MB', 'FRFCFS16GBQuadRank', 'FRFCFS16GBQuadRankLLC4MB',
               'FCFS8GBQuadRank', 'FCFS8GBQuadRankLLC4MB', 'FRFCFS8GBQuadRank',
               'FRFCFS8GBQuadRankLLC4MB', 'FRFCFS64GBQuadRank', 'FRFCFS64GBQuadRankLLC4MB',
               'FRFCFS64GBQuadRankBankedLLC4MB', 'FRFCFS16GBQuadRankBankedLLC4MB'],
    'counter': ['', 'WithAutoCounter', 'WithAutoCounterPrintf'],
    'asserts': ['', 'WithSynthAsserts'],
    'prints': ['', 'WithPrintfSynthesis'],
    'ram': ['', 'WithMultiCycleRamModels'],
    'threading': ['', 'WithModelMultiThreading'],
    'ila': ['', 'WithAutoILA_ILADepth1024', 'WithAutoILA_ILADepth2048',
            'WithAutoILA_ILADepth4096', 'WithAutoILA_ILADepth8192', 'WithAutoILA_ILADepth16384'],
    'nic_mode': ['normal', 'loopback'],
}


class SharedInputCache:
    """Share each target's elaboration without holding other targets up."""

    def __init__(self):
        self._lock = threading.Lock()
        self._futures = {}

    def get(self, key, factory):
        with self._lock:
            future = self._futures.get(key)
            owner = future is None
            if owner:
                future = self._futures[key] = Future()
        if owner:
            try:
                future.set_result(factory())
            except BaseException as error:
                future.set_exception(error)
        return future.result()


def bounded_results(function, items, jobs):
    """Keep at most jobs rows in flight, including for very large products."""
    items = iter(items)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = {pool.submit(function, item) for item in itertools.islice(items, jobs)}
        while pending:
            done, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                yield future.result()
                try:
                    item = next(items)
                except StopIteration:
                    continue
                pending.add(pool.submit(function, item))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)


def input_identity(manifest, target, schema=INPUT_SCHEMA):
    return identity([schema, manifest['frontend_sha256'], manifest['sources'], target['configs']])


def adaptation_error(directory):
    """Reject a target that elaborated without any observable DUT bridges.

    In particular, adapting an outer multi-chip Config does not adapt the
    independent child Parameters. Their unobserved hardware can be pruned by
    the compiler, yielding complete collateral for an empty simulation.
    """
    annotations = directory / 'FireSim.frontend.anno.json'
    if not annotations.exists():
        return None
    infrastructure = {'midas.widgets.PeekPokeBridgeModule',
                      'midas.widgets.ResetPulseBridgeModule',
                      'midas.widgets.ClockBridgeModule'}
    bridges = [a for a in json.loads(annotations.read_text())
               if a.get('class', '').endswith('.BridgeAnnotation')]
    if any(a.get('widgetClass') not in infrastructure for a in bridges):
        return None
    with (directory / 'FireSim.fir').open() as stream:
        for line in stream:
            if re.match(r'^  module (?:DigitalTop|ChipTop)(?:_\d+)?\s*:', line):
                return ('ChipTop hardware has only harness infrastructure bridges; '
                        'the FireSim adaptation did not expose the DUT. '
                        'Multi-chip child Parameters require their own adaptation.')
    return None


def snapshot_blackboxes(directory):
    """Detach generated external RTL from shared frontend preprocessing paths."""
    annotations = directory / 'FireSim.anno.json'
    original = directory / 'FireSim.frontend.anno.json'
    shutil.copy2(annotations, original)
    rows = json.loads(original.read_text())
    products = {original.name: digest(original)}
    resources = []
    copied = {}

    def visit(value):
        if isinstance(value, list):
            for child in value:
                visit(child)
        elif isinstance(value, dict):
            if value.get('class') == 'firrtl.transforms.BlackBoxPathAnno':
                source = Path(value['path'])
                if not source.is_absolute():
                    source = ROOT / source
                if str(source) in copied:
                    value['path'] = copied[str(source)]
                    return
                expected = digest(source)
                relative = Path('blackboxes') / expected / source.name
                destination = directory / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
                if digest(destination) != expected or digest(source) != expected:
                    raise RuntimeError('External RTL changed while snapshotting: ' + str(source))
                products[str(relative)] = expected
                resources.append({'source': str(source), 'snapshot': str(relative), 'sha256': expected})
                value['path'] = str(destination.resolve())
                copied[str(source)] = value['path']
            for child in value.values():
                visit(child)

    visit(rows)
    # Chisel emits the same JSON array inside the FIRRTL circuit header. Both
    # copies must keep the same relocated paths for the importer's mirror check.
    firrtl = directory / 'FireSim.fir'
    if resources and firrtl.exists():
        text = firrtl.read_text()
        header = re.search(r'(?m)^circuit[^\n]*:%\[', text)
        if header:
            start = header.end()
            while text[start].isspace():
                start += 1
            embedded, end = json.JSONDecoder().raw_decode(text, start)
            if text[end:end + 1] != ']':
                raise ValueError('Malformed embedded FIRRTL annotation delimiter')
            saved = directory / 'FireSim.frontend.fir'
            shutil.copy2(firrtl, saved)
            products[saved.name] = digest(saved)
            visit(embedded)
            firrtl.write_text(text[:start] + json.dumps(embedded) + text[end:])
    write_json(annotations, rows)
    return products, resources


def sources():
    """Index declarations, including source targets missing from an old assembly."""
    declarations = {}
    fingerprints = {}
    roots = [ROOT / 'generators/chipyard/src/main/scala',
             ROOT / 'generators/firechip/chip/src/main/scala',
             ROOT / 'sims/firesim/sim/midas/src/main/scala/configs']
    for root in roots:
        for path in sorted(root.rglob('*.scala')):
            text = path.read_text()
            # Keep newline/offsets for source links; remove commented declarations.
            text = re.sub(r'/\*.*?\*/|//[^\n]*',
                          lambda m: re.sub(r'[^\n]', ' ', m[0]), text, flags=re.S)
            pkg = re.search(r'^package\s+([\w.]+)', text, re.M)
            if not pkg:
                continue
            fingerprints[str(path.relative_to(ROOT))] = digest(path)
            for m in re.finditer(r'^\s*(?:abstract\s+)?class\s+(\w+)', text, re.M):
                declarations[pkg[1] + '.' + m[1]] = {
                    'source': str(path.relative_to(ROOT)),
                    'line': text.count('\n', 0, m.start()) + 1,
                }
    return declarations, fingerprints


def is_named_target(name):
    package, _, cls = name.rpartition('.')
    return (cls.endswith('Config') and not cls.startswith(('With', 'Without')) and
            package in ('chipyard', 'firechip.chip'))


def inventory(args):
    args.output.mkdir(parents=True, exist_ok=True)
    java = args.java.resolve()
    jar = args.jar.resolve()
    command = [str(java), '-cp', str(jar), str(HERE / 'ConfigInventory.java'), str(jar)]
    p = subprocess.run(command, capture_output=True, text=True, check=True, cwd=ROOT)
    (args.output / 'runtime-inventory.tsv').write_text(p.stdout)
    (args.output / 'runtime-inventory.log').write_text(p.stderr)
    declared, fingerprints = sources()
    runtime = {}
    for line in p.stdout.splitlines():
        name, noarg, abstract = line.split('\t')
        runtime[name] = {'noarg': noarg == 'true', 'abstract': abstract == 'true'}
    if 'firechip.chip.WithFireSimMultiChipAdapters' not in runtime:
        raise RuntimeError('Frontend assembly lacks WithFireSimMultiChipAdapters; '
                           'rebuild the frontend or select the updated assembly with --jar')
    targets, fragments = [], []
    for name in sorted(set(runtime) | {n for n in declared if is_named_target(n)}):
        record = dict(name=name, **declared.get(name, {}), **runtime.get(name, {}))
        if not is_named_target(name):
            fragments.append(record)
            continue
        if name not in runtime:
            record.update(eligibility='unresolved', reason='Source class missing from frontend assembly')
        elif record['abstract'] or not record['noarg']:
            record.update(eligibility='excluded', reason='Abstract or requires constructor arguments')
        elif record.get('source', '').endswith('/SpikeConfigs.scala'):
            record.update(eligibility='excluded', reason='Spike-simulated software tile, not synthesizable RTL')
        elif name == 'chipyard.AbstractTraceGenConfig':
            record.update(eligibility='excluded', reason='TraceGen composition base without traffic-generator tiles; '
                          'concrete subclasses add WithTraceGen, WithBoomTraceGen, or WithL2TraceGen. '
                          'The base alone has no producer on its system bus and cannot elaborate.')
        else:
            record.update(eligibility='candidate', reason='Requires actual FireSim elaboration and compilation')
        if name.startswith('chipyard.'):
            record['configs'] = ['firechip.chip.WithFireSimMultiChipAdapters',
                                 'firechip.chip.WithDefaultFireSimBridges',
                                 'firechip.chip.WithMinimalFireSimDesignTweaks',
                                 'chipyard.config.WithTraceIO', name]
            record['adaptation'] = 'Default bridge binders, observable tile traces, passthrough clocks, '
            record['adaptation'] += 'FireSim clock/reset harness and required gate/debug changes; target '
            record['adaptation'] += 'frequencies, memory aperture and peripherals retain their Config values.'
            record['adaptation'] += ' Independent multi-chip child Parameters receive the same '
            record['adaptation'] += 'adaptation while reserving ports connected by multi-harness binders.'
            if record.get('source', '').endswith('/TracegenConfigs.scala'):
                # WithDefaultFireSimBridges omits SuccessPort. TraceGen's
                # original harness terminates on that signal; preserve it.
                record['configs'].insert(0, 'firechip.chip.WithSuccessBridge')
                record['adaptation'] += ' TraceGen success remains observable through GroundTestBridge.'
        else:
            record['configs'] = [name]
        targets.append(record)
    count = sum(t['eligibility'] != 'excluded' for t in targets)
    report = {'schema': 1, 'root': str(ROOT), 'frontend': str(jar),
              'frontend_sha256': digest(jar), 'java': str(java),
              'inventory_command': command, 'sources': fingerprints,
              'targets': targets, 'fragments': fragments,
              'platforms': PLATFORMS, 'axes': AXES,
              'upstream': json.loads((HERE / 'upstream.json').read_text()),
              'planned_rows': count * len(PLATFORMS) * __import__('math').prod(map(len, AXES.values())),
              'scope': 'Named top-level chipyard and firechip.chip Config classes; declared finite option axes. '
                       'Other generators, parameterized fragments, target modifier combinations, partition/QSFP '
                       'and custom numeric settings still require inventory expansion.'}
    write_json(args.output / 'inventory.json', report)
    print(json.dumps({'targets': dict(Counter(t['eligibility'] for t in targets)),
                      'planned_rows': report['planned_rows'], 'inventory': str(args.output / 'inventory.json')}))


def execute(command, directory, timeout, env):
    directory.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    timed_out = False
    with (directory / 'stdout.log').open('w') as out, (directory / 'stderr.log').open('w') as err:
        # A fresh process group allows a timeout to terminate firtool descendants.
        p = subprocess.Popen(command, cwd=ROOT, env=env, stdout=out, stderr=err, start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
            code = p.wait()
            timed_out = True
        except BaseException:
            import signal
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            raise
    return {'command': command, 'returncode': code, 'timeout': timed_out,
            'seconds': round(time.monotonic() - start, 3),
            'stderr_tail': (directory / 'stderr.log').read_text(errors='replace')[-6000:]}


def complete_files(directory, platform):
    """Use the real production publication inventory, before resource appending."""
    names = publication.output_names('FireSim-generated', platform)
    names[names.index('post-bridge-extraction.json')] = 'post-bridge-extraction-all.json'
    names += [p.name for p in directory.glob('FireSim-generated.*.ipgen.tcl')]
    listing = directory / 'firrtl_black_box_resource_files.f'
    if listing.exists():
        if listing.is_symlink():
            return {}, 'Symlink blackbox resource listing'
        names.append(listing.name)
        for line in listing.read_text().splitlines():
            if not line.strip():
                continue
            path = Path(line.strip())
            if not path.is_absolute():
                path = directory / path
            try:
                relative = path.relative_to(directory.resolve())
                if path.resolve() != directory.resolve() / relative:
                    raise ValueError('symlink or non-normal resource path')
            except ValueError:
                return {}, 'Blackbox output resource escapes candidate: ' + str(path)
            names.append(str(relative))
    products = {}
    for name in names:
        path = directory / name
        if not path.is_file() or path.is_symlink():
            return {}, 'Missing compiler output: ' + name
        if name in ['FireSim-generated' + s for s in ('.sv', '.const.h', '.const.vh', '.memory-origins.json')] and not path.stat().st_size:
            return {}, 'Empty compiler output: ' + name
        if name.endswith('.json'):
            try:
                if not isinstance(json.loads(path.read_text()), (dict, list)):
                    raise ValueError('JSON must be an object or array')
            except ValueError as error:
                return {}, 'Invalid compiler output ' + name + ': ' + str(error)
        products[name] = digest(path)
    return products, None


def run(args):
    manifest = json.loads(args.inventory.read_text())
    if digest(manifest['frontend']) != manifest['frontend_sha256']:
        raise RuntimeError('Frontend assembly changed; regenerate inventory')
    _, fingerprints = sources()
    if fingerprints != manifest['sources']:
        raise RuntimeError('Inventoried sources changed; regenerate inventory')
    targets = [t for t in manifest['targets'] if t['eligibility'] != 'excluded' and
               (not args.target or t['name'] in args.target)]
    if args.target and set(args.target) != {t['name'] for t in targets}:
        raise ValueError('Unknown or excluded target selection')
    platforms = args.platform or list(manifest['platforms'])
    axes = {k: ([v[0]] if args.baseline else v) for k, v in manifest['axes'].items()}
    selections = {}
    for selection in args.axis or []:
        key, value = selection.split('=', 1)
        if key not in axes or value not in manifest['axes'][key]:
            raise ValueError('Unknown axis setting: ' + selection)
        if value not in selections.setdefault(key, []):
            selections[key].append(value)
    axes.update(selections)
    args.output.mkdir(parents=True, exist_ok=True)
    compiler_hash = digest(args.compiler)
    pinned = args.output.resolve() / 'compiler' / ('goldengate-circt-' + compiler_hash)
    pinned.parent.mkdir(exist_ok=True)
    if not pinned.exists():
        shutil.copy2(args.compiler, pinned)
    if digest(pinned) != compiler_hash:
        raise RuntimeError('Pinned compiler hash mismatch')
    env = dict(os.environ)
    env['RISCV'] = str(ROOT / '.conda-env/riscv-tools')
    env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
    invocation = {'inventory_sha256': digest(args.inventory), 'compiler_sha256': compiler_hash,
                  'targets': [t['name'] for t in targets], 'platforms': platforms, 'axes': axes,
                  'runner_sha256': digest(Path(__file__)), 'publication_sha256': digest(PUBLICATION)}
    invocation['planned_rows'] = len(targets) * len(platforms) * __import__('math').prod(map(len, axes.values()))
    write_json(args.output / ('selection-' + identity(invocation)[:16] + '.json'), invocation)
    inputs = SharedInputCache()

    def elaborate(target):
        # Elaboration is independent of platform/compiler settings and reused
        # only for the same frontend, sources and composed Config identities.
        key = input_identity(manifest, target)
        directory = args.output.resolve() / 'inputs' / key
        receipt = directory / 'result.json'
        result = json.loads(receipt.read_text()) if receipt.exists() else None
        if result and result['status'] == 'elaborated':
            if any(not (directory / p).is_file() or digest(directory / p) != h
                   for p, h in result['products'].items()):
                raise RuntimeError('Cached elaboration modified: ' + target['name'])
        if not result or (args.retry_failures and result['status'] != 'elaborated'):
            command = [manifest['java'], '-Xmx' + args.java_heap, '-cp', manifest['frontend'],
                       'chipyard.Generator', '--target-dir', str(directory), '--name', 'FireSim',
                       '--top-module', 'firechip.chip.FireSim', '--configs', ','.join(target['configs'])]
            # Vendor preprocessors can write a shared path outside target-dir.
            # Serialize frontend generation through the resource snapshot.
            frontend_lock = ROOT / '.local/config-matrix/frontend.lock'
            frontend_lock.parent.mkdir(parents=True, exist_ok=True)
            with frontend_lock.open('w') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                result = execute(command, directory, args.elaboration_timeout, env)
                extra, resources = ({}, [])
                if result['returncode'] == 0:
                    try:
                        extra, resources = snapshot_blackboxes(directory)
                    except (OSError, ValueError, KeyError, RuntimeError) as error:
                        result.update(returncode=1, resource_error=str(error))
            products = {p: digest(directory / p) for p in ('FireSim.fir', 'FireSim.anno.json')
                        if (directory / p).is_file() and (directory / p).stat().st_size}
            good = result['returncode'] == 0 and len(products) == 2
            products.update(extra)
            result.update(target=target['name'], configs=target['configs'], products=products,
                          input_schema=INPUT_SCHEMA, resources=resources,
                          status='elaborated' if good else 'elaboration_failed')
            write_json(receipt, result)
        if result['status'] == 'elaborated':
            # This validation is independent of the immutable frontend receipt.
            result = dict(result, adaptation_error=adaptation_error(directory))
        print(target['name'], result['status'], flush=True)
        return directory, result

    def compile_row(item):
        target, platform, settings = item
        key = identity([target['name'], target['configs'], platform, settings, compiler_hash, manifest['frontend_sha256'],
                        manifest['sources'], invocation['runner_sha256'], invocation['publication_sha256']])
        directory = args.output.resolve() / 'rows' / key
        receipt = directory / 'result.json'
        source, frontend = inputs.get(target['name'], lambda: elaborate(target))
        if receipt.exists():
            prior = json.loads(receipt.read_text())
            if prior['status'] == 'compiled':
                if any(not (directory / 'candidate' / p).is_file() or digest(directory / 'candidate' / p) != h
                       for p, h in prior['products'].items()):
                    raise RuntimeError('Compiled products modified: ' + key)
                return prior
            if not args.retry_failures:
                return prior
        base = manifest['platforms'][platform]
        row = {'target': target['name'], 'platform': platform, 'settings': settings,
               'compiler_sha256': compiler_hash, 'frontend_sha256': manifest['frontend_sha256'],
               'input_schema': INPUT_SCHEMA,
               'input_dir': str(source), 'inputs': frontend['products'], 'row_id': key}
        if base is None:
            row.update(status='platform_unresolved', reason='Requested platform has no identified implementation')
        elif frontend['status'] != 'elaborated':
            row.update(status='elaboration_failed', reason=str(source / 'result.json'))
        elif frontend.get('adaptation_error'):
            row.update(status='adaptation_failed', reason=frontend['adaptation_error'])
        else:
            profile = '_'.join([v for k, v in settings.items() if v and k != 'nic_mode'] + [base])
            candidate = directory / 'candidate'
            # A failed previous candidate must not contribute stale products.
            if candidate.exists():
                shutil.rmtree(candidate)
            command = [str(pinned), str(source / 'FireSim.fir'), '--annotation-file',
                       str(source / 'FireSim.anno.json'), '--output-dir', str(candidate),
                       '--compile-baseline', '--platform-config', profile,
                       '--nic-mode=' + settings['nic_mode'],
                       '--output-filename-base', 'FireSim-generated']
            row.update(execute(command, directory, args.compile_timeout, env))
            products, output_error = complete_files(candidate, platform) if row['returncode'] == 0 else ({}, None)
            row.update(profile=profile, products=products, output_error=output_error,
                       status='compiled' if row['returncode'] == 0 and output_error is None else 'compile_failed')
        write_json(receipt, row)
        print(row['target'], platform, row['status'], settings, flush=True)
        return row

    # Bounded batches avoid queuing millions of Futures for the full crossbar.
    # Finish each target's rows before elaborating the next; a long elaboration
    # queue must not delay or hide compiler failures on earlier targets.
    counts = Counter()
    remaining = args.max_rows
    def selected_rows():
        nonlocal remaining
        for target in targets:
            if remaining == 0:
                break
            items = ((target, p, dict(zip(axes, values))) for p in platforms
                     for values in itertools.product(*axes.values()))
            if remaining is not None:
                items = itertools.islice(items, remaining)
            for item in items:
                yield item
                if remaining is not None:
                    remaining -= 1
    for result in bounded_results(compile_row, selected_rows(), args.jobs):
        counts[result['status']] += 1
    summary = dict(invocation, counts=dict(counts), attempted_rows=sum(counts.values()))
    summary['selection_complete'] = counts['compiled'] == invocation['planned_rows']
    summary['full_matrix_complete'] = summary['selection_complete'] and invocation['planned_rows'] == manifest['planned_rows']
    write_json(args.output / 'summary.json', summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary['selection_complete'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    inv = sub.add_parser('inventory')
    inv.add_argument('--jar', type=Path, default=ROOT / '.classpath_cache/firechip.jar')
    inv.add_argument('--java', type=Path, default=ROOT / '.conda-env/bin/java')
    inv.add_argument('--output', type=Path, required=True)
    runner = sub.add_parser('run')
    runner.add_argument('--inventory', type=Path, required=True)
    runner.add_argument('--compiler', type=Path, required=True)
    runner.add_argument('--output', type=Path, required=True)
    runner.add_argument('--target', action='append')
    runner.add_argument('--platform', choices=PLATFORMS, action='append')
    runner.add_argument('--baseline', action='store_true', help='First value on each axis; all other rows remain untested')
    runner.add_argument('--axis', action='append', help='Select declared values; repeat to select several, e.g. counter=WithAutoCounter')
    runner.add_argument('--max-rows', type=int)
    runner.add_argument('--jobs', type=int, default=2)
    runner.add_argument('--java-heap', default='8G')
    runner.add_argument('--elaboration-timeout', type=int, default=900)
    runner.add_argument('--compile-timeout', type=int, default=900)
    runner.add_argument('--retry-failures', action='store_true')
    args = parser.parse_args()
    if args.command == 'run' and (args.jobs < 1 or (args.max_rows is not None and args.max_rows < 1)):
        parser.error('jobs and max-rows must be positive')
    if args.command == 'inventory':
        return inventory(args)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / 'matrix.lock').open('w') as lock:
        # Independent runs may use separate output directories concurrently.
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return run(args)


if __name__ == '__main__':
    raise SystemExit(main())

"""Remove phase dumps of successful native rows and generated sealed regressions."""

import datetime
import hashlib
import json
import os
import shutil
import stat
from pathlib import Path

directory = Path(__file__).resolve().parent
base = directory.parent
cutoff = datetime.datetime(2026, 11, 23, 12, tzinfo=datetime.timezone.utc).timestamp()
cohorts = (
    'current-source-remaining-baseline-20261120',
    'latest-hardware-baseline-20261120',
    'current-frontend-crossbar-baseline-20261120',
    'baseline-corigine-fased-timing-current',
    'baseline-corigine-fased-egress-current',
    'baseline-corigine-fased-ingress-current',
    'baseline-corigine-fased-mmio-current',
    'baseline-corigine-fased-host-current',
    'baseline-corigine-fased-xbar-current',
    'baseline-corigine-fased-headers-current',
    'baseline-corigine-fased-ddr-mmio-current',
    'baseline-other-platforms-fased-ddr-mmio-current',
    'baseline-other-platforms-fased-xbar-current',
    'baseline-other-platforms-fased-headers-current',
    'baseline-corigine-cva6-current',
    'baseline-other-platforms-cva6-current',
    'unit-observer-matrix-20261122',
    'debug-rob-memory-counter-crossbar-v2-20261122',
    'gcd-hls-busy-recovery-20261122',
    'gcd-hls-memory-counter-crossbar-20261122',
    'unittest-platforms-20261122',
    'noceval-native-baselines-20261122',
    'tacit-observer-first24-20261123',
)


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def save(ledger, record):
    ledger.write(json.dumps(record, separators=(',', ':')) + '\n')
    ledger.flush()
    os.fsync(ledger.fileno())


def available():
    disk = os.statvfs(base)
    return disk.f_bavail * disk.f_frsize


def check(path, root):
    if not path.is_relative_to(root) or path.resolve() != path:
        raise ValueError(f'Unexpected generated location: {path}')


def purge_special(ledger):
    root = base / 'noceval-runtime-all9-20261122'
    report_path = root / 'verification.json'
    report, digest = read(report_path)
    if report['status'] != 'passed' or not report['all_invocations_finished'] or len(report['cases']) != 9:
        raise ValueError('Expected sealed NoCEval runtime build audit')
    for case in report['cases']:
        path = Path(case['runtime_receipt'])
        if not path.is_relative_to(root):
            continue
        check(path, root)
        data, native_digest = read(path)
        if data['status'] != 'passed' or native_digest != case['runtime_receipt_sha256']:
            raise ValueError(f'Unexpected NoCEval runtime result: {path}')
        outputs = [path.parent / name for name in (
            'control', 'driver', 'generated', 'backend-model', 'backend', 'runtime', 'sdk',
        )]
        for output in outputs:
            check(output, root)
        save(ledger, {'event': 'planned_NoCEval_build_artifact_removal', 'audit_sha256': digest,
                      **case, 'outputs': [str(x) for x in outputs]})
        for output in outputs:
            if output.is_dir():
                shutil.rmtree(output)
    print(f'NoCEval driver build artifacts removed: {available()} bytes available', flush=True)

    root = base / 'tracerv-disabled/regressions'
    report, digest = read(root / 'verification.json')
    if report['verified_rows'] != len(report['rows']) or report['failed_rows'] != 0:
        raise ValueError('Expected sealed TracerV regression audit')
    for row in report['rows']:
        command = row['command']
        candidate = Path(command[command.index('--output-dir') + 1])
        check(candidate, root)
        if row['status'] != 'verified' or row['returncode'] != 0 or candidate.name != 'candidate':
            raise ValueError(f'Unexpected TracerV regression result: {candidate}')
        save(ledger, {'event': 'planned_TracerV_regression_artifact_removal', 'audit_sha256': digest,
                      'candidate': str(candidate), **{k: row[k] for k in (
                          'target', 'platform', 'settings', 'compiler_sha256', 'reference_receipt_sha256',
                      )}})
        if candidate.is_dir():
            shutil.rmtree(candidate)
    print(f'TracerV regression artifacts removed: {available()} bytes available', flush=True)


def purge_dumps(ledger, cohort):
    root = base / cohort
    deleted_files = deleted_blocks = deleted_rows = 0
    for receipt in sorted((root / 'rows').glob('*/result.json')):
        if receipt.stat().st_mtime >= cutoff:
            continue
        try:
            row, sha = read(receipt)
        except json.JSONDecodeError:
            continue
        if row.get('status') != 'compiled' or row.get('returncode') != 0 or not row.get('products'):
            continue
        cmd = row['command']
        candidate = receipt.parent / 'candidate'
        if row['row_id'] != receipt.parent.name or cmd[cmd.index('--output-dir') + 1] != str(candidate):
            raise ValueError(f'Unexpected native success receipt: {receipt}')
        check(candidate, root)
        if not candidate.is_dir() or candidate.stat().st_mtime >= cutoff:
            continue
        keep = set(row['products']) | {
            'post-debug-synthesis-all.json', 'post-host-clock-wiring-all.json', 'post-bridge-extraction-all.json',
        }
        dumps = []
        with os.scandir(candidate) as entries:
            for entry in entries:
                name = entry.name
                phase_dump = name.startswith('post-') and name.endswith(('.fir', '.mlir', '.json'))
                archived_dump = name.startswith('unpublished-intermediates') and name.endswith('.tar.gz')
                if name in keep or not (phase_dump or archived_dump):
                    continue
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISREG(info.st_mode) and info.st_mtime < cutoff:
                    dumps.append((name, info.st_blocks * 512 if info.st_nlink == 1 else 0))
        if not dumps:
            continue
        loose_archive = receipt.parent / 'unpublished-intermediates.tar.gz'
        if loose_archive.is_file() and not loose_archive.is_symlink() and (receipt.parent / 'unpublished-archive.json').is_file():
            info = loose_archive.stat()
            dumps.append(('../' + loose_archive.name, info.st_blocks * 512 if info.st_nlink == 1 else 0))
        row_bytes = sum(size for _, size in dumps)
        save(ledger, {'event': 'planned_phase_dump_removal', 'receipt': str(receipt),
                      'receipt_sha256': sha, 'allocated_bytes': row_bytes,
                      'files': len(dumps), 'checks': ['native_compile', 'native_products'],
                      **{k: row[k] for k in ('target', 'platform', 'settings', 'compiler_sha256', 'frontend_sha256')}})
        for name, _ in dumps:
            (candidate / name).unlink()
        deleted_rows += 1
        deleted_files += len(dumps)
        deleted_blocks += row_bytes
        if deleted_rows % 100 == 0:
            print(f'{cohort}: {deleted_rows} successful rows pruned, {available()} bytes available', flush=True)
    save(ledger, {'event': 'phase_dumps_removed', 'cohort': cohort, 'successful_rows': deleted_rows,
                  'files': deleted_files, 'allocated_bytes': deleted_blocks})
    print(f'{cohort}: {deleted_rows} rows, {deleted_files} dumps, {deleted_blocks} bytes, {available()} bytes available', flush=True)


with (directory / 'successful-phase-purge.jsonl').open('a') as ledger:
    purge_special(ledger)
    for cohort in cohorts:
        purge_dumps(ledger, cohort)

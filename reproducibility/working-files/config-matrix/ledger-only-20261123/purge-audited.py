import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

base = Path(__file__).resolve().parent.parent
cohorts = (
    ('spi-cs-observer-20261122', 'spi-all540-final-audit-20261122/verification.json', 540),
    ('constellation-target-baseline-20261122', 'constellation-all1040-final-audit-v2-20261122/verification.json', 1040),
)


def read(path):
    data = path.read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def record(stream, row):
    stream.write(json.dumps(row, separators=(',', ':')) + '\n')


def flush(stream):
    stream.flush()
    os.fsync(stream.fileno())


def check_path(path, parent):
    if not path.is_relative_to(parent) or path.resolve() != path:
        raise ValueError(f'Unexpected path: {path}')


with (Path(__file__).parent / 'audited-purge.jsonl').open('a') as ledger:
    for cohort, report_path, count in cohorts:
        if len(sys.argv) > 1 and cohort != sys.argv[1]:
            continue
        root = base / cohort
        report, report_sha = read(base / report_path)
        if not report['status'].startswith('passed_independent_') or len(report['rows']) != count:
            raise ValueError(f'Unexpected audit: {report_path}')
        deletions = []
        ids = set()
        for evidence in report['rows']:
            row_id = evidence['row_id']
            if row_id in ids or len(row_id) != 64:
                raise ValueError(f'Invalid or duplicate row ID: {row_id}')
            ids.add(row_id)
            row_dir = Path(evidence.get('native_receipt', root / 'rows' / row_id / 'result.json')).parent
            sdk_path = Path(evidence.get('SDK_receipt', root / 'sdk' / row_id / 'result.json'))
            allowed = {root}
            if cohort == 'constellation-target-baseline-20261122':
                allowed.add(base / 'constellation-platform-baseline-20261122')
            if row_dir.parent.parent not in allowed or row_dir.parent.name != 'rows' or row_dir.name != row_id:
                raise ValueError(f'Unexpected native run directory: {row_dir}')
            if sdk_path.parent.parent.parent not in allowed or sdk_path.parent.parent.name != 'sdk' or sdk_path.parent.name != row_id or sdk_path.name != 'result.json':
                raise ValueError(f'Unexpected SDK receipt: {sdk_path}')
            check_path(row_dir, base)
            check_path(sdk_path, base)
            native, native_sha = read(row_dir / 'result.json')
            sdk, sdk_sha = read(sdk_path)
            if (
                native_sha != evidence['native_receipt_sha256']
                or sdk_sha != evidence.get('SDK_receipt_sha256', evidence.get('sdk_receipt_sha256'))
                or native['status'] != 'compiled'
                or native['returncode'] != 0
                or sdk['returncode'] != 0
                or any(native[key] != evidence[key] for key in ('row_id', 'target', 'platform'))
            ):
                raise ValueError(f'Unexpected run receipts: {row_id}')
            generated = [row_dir / 'candidate', row_dir / 'unpublished-intermediates.tar.gz']
            generated += [sdk_path.parent / name for name in ('probe.cpp', 'probe.d', 'probe.o')]
            for path in generated:
                check_path(path, base)
            record(ledger, {
                'event': 'planned_audited_output_removal', 'report': report_path,
                'report_sha256': report_sha, 'checks': report['status'],
                'target': native['target'], 'platform': native['platform'], 'settings': native['settings'],
                'row_id': row_id, 'compiler_sha256': native['compiler_sha256'],
                'frontend_sha256': native['frontend_sha256'], 'inputs': native['inputs'],
                'native_receipt': str(row_dir / 'result.json'), 'native_receipt_sha256': native_sha,
                'sdk_receipt': str(sdk_path), 'sdk_receipt_sha256': sdk_sha,
                'generated_paths': [str(path) for path in generated],
            })
            deletions.append((row_id, generated))
        flush(ledger)
        removed = 0
        for row_id, generated in deletions:
            deleted = []
            for path in generated:
                if path.is_dir():
                    shutil.rmtree(path)
                elif path.exists():
                    path.unlink()
                else:
                    continue
                removed += 1
                deleted.append(str(path))
            record(ledger, {'event': 'audited_outputs_removed', 'row_id': row_id, 'paths': deleted})
        flush(ledger)
        disk = os.statvfs(base)
        print(f'{cohort}: {count} verified rows, {removed} removed paths, {disk.f_bavail * disk.f_frsize} bytes available', flush=True)

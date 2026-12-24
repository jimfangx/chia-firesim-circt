"""Remove duplicate failed matrix artifacts, keeping the newest failure per case."""

import hashlib
import json
import os
import shutil
from collections import defaultdict
from pathlib import Path

base = Path(__file__).resolve().parent.parent
ledger_path = Path(__file__).parent / 'superseded-failure-purge.jsonl'
statuses = {'compile_failed', 'elaboration_failed', 'adaptation_failed'}


def receipts():
    for cohort in base.iterdir():
        if not cohort.is_dir() or cohort.is_symlink():
            continue
        for root in (cohort, cohort / 'rocket', cohort / 'shuttle-other8', cohort / 'initial-native'):
            yield from (root / 'rows').glob('*/result.json')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect(path):
    if path.resolve() != path:
        return None
    before = path.stat()
    raw = path.read_bytes()
    if path.stat().st_mtime_ns != before.st_mtime_ns:
        return None
    data = json.loads(raw)
    if data.get('status') not in statuses or data.get('row_id') != path.parent.name:
        return None
    if not isinstance(data.get('settings'), dict) or not data.get('target') or not data.get('platform'):
        return None
    settings = {name: value for name, value in data['settings'].items() if value not in ('', None)}
    settings.setdefault('nic_mode', 'normal')
    parameters = data.get('compiler_parameter_values', {})
    identity = (data['target'], data['platform'], json.dumps(settings, sort_keys=True),
                json.dumps(parameters, sort_keys=True))
    return identity, before.st_mtime_ns, digest(raw), data


groups = defaultdict(list)
for receipt in sorted(set(receipts())):
    try:
        result = inspect(receipt)
    except (FileNotFoundError, json.JSONDecodeError):
        continue
    if result:
        identity, time, sha, data = result
        groups[identity].append((receipt, time, sha, data))

removed = 0
with ledger_path.open('a') as ledger:
    for runs in groups.values():
        if len(runs) < 2:
            continue
        runs.sort(key=lambda entry: entry[1], reverse=True)
        latest, latest_time, latest_sha, _ = runs[0]
        planned = []
        for receipt, time, sha, data in runs[1:]:
            if time >= latest_time:
                continue
            candidate = receipt.parent / 'candidate'
            if candidate.is_dir():
                command = data.get('command', [])
                if '--output-dir' not in command or Path(command[command.index('--output-dir') + 1]) != candidate:
                    continue
            artifacts = [candidate, receipt.parent / 'stdout.log', receipt.parent / 'stderr.log']
            artifacts = [path for path in artifacts if path.exists()]
            if not artifacts or any(path.resolve() != path for path in artifacts):
                continue
            ledger.write(json.dumps({
                'event': 'planned_superseded_failure_removal',
                'receipt': str(receipt), 'receipt_sha256': sha, 'receipt_modified_ns': time,
                'retained_latest_receipt': str(latest), 'retained_latest_receipt_sha256': latest_sha,
                'retained_latest_receipt_modified_ns': latest_time,
                'artifacts': [str(path) for path in artifacts],
                **{key: data.get(key) for key in ('target', 'platform', 'settings', 'compiler_sha256',
                                                  'frontend_sha256', 'status', 'returncode', 'stderr_tail')},
            }, separators=(',', ':')) + '\n')
            planned.append((receipt, sha, artifacts))
        if not planned:
            continue
        ledger.flush()
        os.fsync(ledger.fileno())
        if digest(latest.read_bytes()) != latest_sha:
            continue
        for receipt, sha, artifacts in planned:
            if digest(receipt.read_bytes()) != sha:
                continue
            for path in artifacts:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink(missing_ok=True)
            removed += 1
            ledger.write(json.dumps({'event': 'superseded_failure_outputs_removed', 'receipt': str(receipt)}) + '\n')
        if removed and removed % 100 < len(planned):
            disk = os.statvfs(base)
            print(f'{removed} older failures removed; {disk.f_bavail * disk.f_frsize} bytes available', flush=True)
    ledger.flush()
    os.fsync(ledger.fileno())

print(f'{removed} superseded failures removed. {len(groups)} failed case identities indexed.', flush=True)

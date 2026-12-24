"""Attach successful Virgo replay receipts before removing their generated products."""

import json
import os
from pathlib import Path
import shutil
import time

directory = Path(__file__).resolve().parent
report_path = directory / 'case-resolutions.json'


def attach(index, result):
    report = json.loads(report_path.read_text())
    case = next(row for row in report['case_resolutions'] if row['index'] == index)
    case['compatible_platform_replay'] = result
    temporary = report_path.with_suffix('.tmp')
    with temporary.open('w') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(report_path)


def seal(index):
    receipt = directory / f'virgo-{index}-f2-result.json'
    result = json.loads(receipt.read_text())
    assert result['platform'] == 'f2' and result['original_index'] == index
    attach(index, {'status': result['status'], 'receipt': str(receipt),
                   'compiler_sha256': result['compiler_sha256'],
                   'elapsed_seconds': result['elapsed_seconds']})
    if result['status'] == 'compiled':
        assert result['products'] and result['returncode'] == 0
        workspace = directory / f'virgo-{index}-f2'
        if workspace.is_dir() and workspace.resolve() == workspace:
            shutil.rmtree(workspace)
    print(index, result['status'], flush=True)


if __name__ == '__main__':
    seal(59)
    deadline = time.monotonic() + 2500
    result = directory / 'virgo-60-f2-result.json'
    while not result.exists() and time.monotonic() < deadline:
        time.sleep(10)
    if result.exists():
        seal(60)
    else:
        attach(60, {'status': 'no_terminal_receipt'})

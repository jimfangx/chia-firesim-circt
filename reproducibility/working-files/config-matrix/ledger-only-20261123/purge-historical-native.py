"""Remove generated candidates from terminal, early native surveys."""

import collections
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

directory = Path(__file__).resolve().parent
base = directory.parent
cohorts = (
    'baseline-all',
    'baseline-cached-u250',
    'baseline-corigine-ddr-current',
    'baseline-corigine-fased-token-current',
    'baseline-corigine-multi-uart-current',
    'baseline-current-u250',
    'baseline-f2-upstream64-current',
    'baseline-nitefury-current',
    'baseline-ring-current',
    'baseline-xbar-current',
    'current-frontend-cached-baseline-20261120',
    'current-source-baseline-20261120',
    'ddr-organizations-native',
    'host-id-reuse-platforms-20261120',
    'library-rocc-memory-counter-crossbar-20261120',
    'library-rocc-memory-counter-crossbar-v2-20261120',
    'library-rocc-memory-counter-crossbar-v3-20261120',
    'library-rocket-expanded-baseline-20261120',
    'no-dram-additional',
    'tracerv-instrumented',
    'tracerv-native',
    'vitis-current-baseline-20261120',
    'multi-tsi/initial-native',
)


def log(stream, entry):
    stream.write(json.dumps(entry, separators=(',', ':')) + '\n')


def commit(stream):
    stream.flush()
    os.fsync(stream.fileno())


def load(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


with (directory / 'historical-native-purge.jsonl').open('a') as ledger:
    for cohort in cohorts:
        if len(sys.argv) > 1 and cohort not in sys.argv[1:]:
            continue
        root = base / cohort
        summary, summary_sha = load(root / 'summary.json')
        rows = root / 'rows'
        if rows.resolve() != rows:
            raise ValueError(f'Unexpected row directory: {rows}')
        counts = collections.Counter()
        successful = []
        for receipt in sorted(rows.glob('*/result.json')):
            result, receipt_sha = load(receipt)
            # A survey may contain earlier selections in the same output root.
            if (
                result.get('compiler_sha256') != summary['compiler_sha256']
                or result.get('target') not in summary['targets']
                or result.get('platform') not in summary['platforms']
                or set(result.get('settings', {})) != set(summary['axes'])
                or any(result['settings'][key] not in values for key, values in summary['axes'].items())
            ):
                continue
            counts[result['status']] += 1
            if result['status'] != 'compiled':
                continue
            candidate = receipt.parent / 'candidate'
            command = result.get('command', [])
            if (
                receipt.resolve() != receipt
                or candidate.resolve() != candidate
                or result['row_id'] != receipt.parent.name
                or result.get('returncode') != 0
                or result.get('timeout')
                or not result.get('products')
                or '--output-dir' not in command
                or command[command.index('--output-dir') + 1] != str(candidate)
            ):
                raise ValueError(f'Unexpected successful receipt: {receipt}')
            successful.append((receipt, receipt_sha, result, candidate))
        if dict(counts) != summary['counts'] or sum(counts.values()) != summary['attempted_rows']:
            print(f'{cohort}: skipped, summary counts {summary["counts"]} differ from {dict(counts)}', flush=True)
            continue
        for receipt, receipt_sha, result, candidate in successful:
            candidate_exists = candidate.is_dir()
            log(ledger, {
                'event': 'planned_native_output_removal', 'checks': ['native_compile', 'native_products'],
                'cohort': cohort, 'summary_sha256': summary_sha, 'receipt': str(receipt),
                'receipt_sha256': receipt_sha, 'candidate': str(candidate), 'candidate_exists': candidate_exists,
                **{key: result[key] for key in (
                    'row_id', 'target', 'platform', 'settings', 'compiler_sha256',
                    'frontend_sha256', 'inputs', 'products', 'seconds'
                )},
            })
        commit(ledger)
        removed = 0
        for receipt, receipt_sha, result, candidate in successful:
            if candidate.is_dir():
                shutil.rmtree(candidate)
                removed += 1
        log(ledger, {'event': 'native_outputs_removed', 'cohort': cohort, 'candidate_directories': removed})
        commit(ledger)
        disk = os.statvfs(base)
        print(f'{cohort}: {removed} successful candidate directories removed, {disk.f_bavail * disk.f_frsize} bytes available', flush=True)

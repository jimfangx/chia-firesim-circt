#!/usr/bin/env python3
"""Run planned cases serially and retain terminal receipts for later analysis."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / '.local/config-matrix'
PLAN = BASE / 'ledger-only-20261123/diverse-option-plan/pending.jsonl'
OUT = BASE / 'diverse-sweep-20261123/queue'
COMPILER = BASE / 'cospike-empty-control-integration-v2-20261123/goldengate-circt-89e450c05a04966caaa2fd35e26b37443bfd4cc65abecdb4f8bec4c2c435c0be'
EXPECTED = '89e450c05a04966caaa2fd35e26b37443bfd4cc65abecdb4f8bec4c2c435c0be'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(stream, data):
    stream.write(json.dumps(data, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def run():
    if sha(COMPILER) != EXPECTED:
        raise RuntimeError('Compiler digest changed')
    OUT.mkdir(parents=True, exist_ok=True)
    cases = [json.loads(line) for line in PLAN.open()]
    existing = set()
    journal = OUT / 'results.jsonl'
    if journal.exists():
        for line in journal.read_text().splitlines():
            entry = json.loads(line)
            if entry.get('event') == 'terminal':
                existing.add(entry['case_id'])
    with journal.open('a') as log:
        for index, case in enumerate(cases):
            case_id = hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()
            if case_id in existing:
                continue
            # The manually launched pilot already completed on this compiler.
            if (case['target'] == 'chipyard.SmallBoomV4Config' and case['platform'] == 'f2'
                    and case['settings'].get('memory') == 'FRFCFS16GBQuadRankBankedLLC4MB'
                    and case['settings'].get('ila') == 'WithAutoILA_ILADepth8192'
                    and case['settings'].get('threading') == 'WithModelMultiThreading'
                    and case['settings'].get('ram') == 'WithMultiCycleRamModels'
                    and case['settings'].get('prints') == 'WithPrintfSynthesis'
                    and case['settings'].get('asserts') == 'WithSynthAsserts'
                    and case['settings'].get('nic_mode') == 'loopback'
                    and not case['settings'].get('counter')):
                path = BASE / 'diverse-sweep-20261123/pilot-boom-f2/summary.json'
                if path.exists() and json.loads(path.read_text())['counts'] == {'compiled': 1}:
                    record(log, {'event': 'terminal', 'case_id': case_id, 'case': case,
                                 'status': 'compiled', 'receipt': str(path), 'receipt_sha256': sha(path)})
                    continue
            inventory = ROOT / case['inventory']
            if case['settings'].get('counter'):
                reference = case.get('counter_activation_reference')
                if not reference and case['target'] in ('chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig'):
                    reference = 'tacit-observer-inventory-20261123/inventory.json'
                if reference:
                    inventory = BASE / reference
            manifest = json.loads(inventory.read_text())
            if manifest.get('library_top_module'):
                runner = 'control_matrix.py'
            elif 'constellation' in str(inventory):
                runner = 'constellation_matrix.py'
            elif 'unit-observer' in str(inventory):
                runner = 'unit_observer_run.py'
            else:
                runner = 'chipyard_matrix.py'
            directory = OUT / ('inventory-' + sha(inventory)[:16])
            directory.mkdir(parents=True, exist_ok=True)
            # Observer inputs already contain selected original counter events.
            source_inputs = inventory.parent / 'inputs'
            destination = directory / 'inputs'
            if source_inputs.is_dir() and not destination.exists():
                shutil.copytree(source_inputs, destination)
            cmd = [sys.executable, str(ROOT / 'automation/config_matrix' / runner), 'run',
                   '--inventory', str(inventory), '--compiler', str(COMPILER), '--output', str(directory),
                   '--target', case['target'], '--platform', case['platform'], '--baseline', '--jobs', '1',
                   '--compile-timeout', '604800', '--elaboration-timeout', '604800']
            for axis, value in case['settings'].items():
                if axis in manifest['axes']:
                    cmd.extend(['--axis', axis + '=' + value])
            case_log = OUT / (case_id + '.log')
            summary = directory / 'summary.json'
            summary.unlink(missing_ok=True)
            record(log, {'event': 'started', 'case_id': case_id, 'index': index,
                         'case': case, 'command': cmd, 'log': str(case_log), 'time': time.time()})
            with case_log.open('w') as stream:
                result = subprocess.run(cmd, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
            data = json.loads(summary.read_text()) if summary.exists() else {}
            counts = data.get('counts', {})
            status = 'compiled' if result.returncode == 0 and counts == {'compiled': 1} else 'failed'
            record(log, {'event': 'terminal', 'case_id': case_id, 'index': index, 'case': case,
                         'status': status, 'returncode': result.returncode, 'log': str(case_log),
                         'summary': data, 'time': time.time(),
                         'activation': 'pending inspection' if case['settings'].get('counter') else 'not requested'})
            print(index, status, case['target'], case['platform'], flush=True)


if __name__ == '__main__':
    run()

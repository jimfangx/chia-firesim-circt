#!/usr/bin/env python3
"""Inspect compiled counter widgets as the independent compilation queue runs."""
import hashlib
import json
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / '.local/config-matrix'
QUEUE = BASE / 'diverse-sweep-20261123/queue'
SELECTION = BASE / 'tacit-observer-inventory-20261123/observer-selection.json'
TACIT = {item['target']: item for item in json.loads(SELECTION.read_text())['targets']}
SPI_LABEL = 'configmatrix_spi_cs_high_periph_cycles'


def audit(entry):
    case = entry['case']
    mode = case['settings'].get('counter')
    if entry['status'] != 'compiled' or not mode:
        return {'status': 'not_applicable'}
    if case['target'] not in TACIT and case['target'] != 'chipyard.SmallSPIFlashRocketConfig':
        return {'status': 'needs_original_event_selection'}
    summary = entry['summary']
    candidates = []
    for root in QUEUE.glob('inventory-*/rows/*/result.json'):
        row = json.loads(root.read_text())
        if row.get('target') == case['target'] and row.get('platform') == case['platform'] and row.get('settings') == case['settings'] and row.get('compiler_sha256') == summary.get('compiler_sha256'):
            candidates.append((root, row))
    if len(candidates) != 1:
        return {'status': 'audit_error', 'reason': f'Expected one matching native receipt, found {len(candidates)}'}
    path, row = candidates[0]
    debug = path.parent / 'candidate/post-debug-synthesis-all.json'
    widgets = [a for a in json.loads(debug.read_text()) if 'widgetClass' in a]
    labels = ([a['label'] for a in TACIT[case['target']]['selected_event_annotations']]
              if case['target'] in TACIT else [SPI_LABEL])
    if mode == 'WithAutoCounter':
        events = [e for w in widgets if w['widgetClass'] == 'midas.widgets.AutoCounterBridgeModule'
                  for e in w['widgetConstructorKey']['eventMetadata']]
        found = [e['label'] for e in events]
        missing = [label for label in labels if not any(name == label or name.endswith('_' + label) for name in found)]
    elif mode == 'WithAutoCounterPrintf':
        formats = [p['format'] for w in widgets if w['widgetClass'] == 'midas.widgets.PrintBridgeModule'
                   for p in w['widgetConstructorKey']['printPorts']]
        missing = [label for label in labels if not any('[AutoCounter] ' + label + ': %d' in fmt for fmt in formats)]
    else:
        return {'status': 'audit_error', 'reason': 'Unknown counter mode'}
    return {'status': 'passed' if not missing else 'activation_missing', 'missing': missing,
            'expected_events': len(labels), 'native_receipt': str(path),
            'native_receipt_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'debug_sha256': hashlib.sha256(debug.read_bytes()).hexdigest()}


def main():
    journal = QUEUE / 'results.jsonl'
    output = QUEUE / 'activation-audit.jsonl'
    done = set()
    if output.exists():
        done = {json.loads(line)['case_id'] for line in output.read_text().splitlines()}
    with output.open('a') as stream:
        while True:
            for line in journal.read_text().splitlines():
                entry = json.loads(line)
                if entry.get('event') != 'terminal' or entry['case_id'] in done:
                    continue
                try:
                    result = audit(entry)
                except (OSError, ValueError, KeyError) as error:
                    result = {'status': 'audit_error', 'reason': str(error)}
                record = {'case_id': entry['case_id'], 'result': result}
                stream.write(json.dumps(record) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
                done.add(entry['case_id'])
                if result['status'] not in ('passed', 'not_applicable'):
                    print(entry['case_id'], result, flush=True)
            time.sleep(30)


if __name__ == '__main__':
    main()

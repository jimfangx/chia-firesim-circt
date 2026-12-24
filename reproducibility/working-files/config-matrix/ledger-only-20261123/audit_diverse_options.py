#!/usr/bin/env python3
"""Audit the diverse sweep's effective compiler options before cleanup.

The compiler profile is reconstructed from the selected axes and checked
against both the recorded command and native receipt. Counter activation is
checked by the existing event audit; FASED architecture is checked by the
existing live-RTL audit. Assertion and printf widgets are recorded when
present. The remaining model-only options are recorded as effective-profile
activation because their behavior is not emitted in the pre-Vivado artifacts.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
QUEUE = ROOT / '.local/config-matrix/diverse-sweep-20261123/queue'
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import audit_diverse_activation
import memory_activation


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write(stream, entry):
    stream.write(json.dumps(entry, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def matching_receipt(case, compiler_sha, entry):
    matches = []
    paths = list(QUEUE.glob('inventory-*/rows/*/result.json'))
    # The manually completed pilot is credited by its summary.json in the
    # queue journal; its native row receipt lives beside that summary.
    credited = entry.get('receipt')
    if credited:
        parent = Path(credited).parent
        paths.extend((parent / 'rows').glob('*/result.json'))
    for path in set(paths):
        try:
            row = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if (row.get('target') == case['target'] and row.get('platform') == case['platform']
                and row.get('settings') == case['settings']
                and row.get('compiler_sha256') == compiler_sha):
            matches.append((path, row))
    return matches


def audit(entry):
    case = entry['case']
    settings = case['settings']
    if entry.get('status') != 'compiled':
        return {'status': 'not_applicable', 'reason': 'Compilation did not succeed'}
    summary = entry.get('summary', {})
    if not summary and entry.get('receipt'):
        try:
            summary = json.loads(Path(entry['receipt']).read_text())
        except (OSError, json.JSONDecodeError):
            summary = {}
    compiler_sha = summary.get('compiler_sha256')
    matches = matching_receipt(case, compiler_sha, entry)
    if len(matches) != 1:
        return {'status': 'audit_error', 'reason': f'Expected one native receipt, found {len(matches)}'}
    receipt, row = matches[0]
    candidate = receipt.parent / 'candidate'
    if not candidate.is_dir() or candidate.resolve() != candidate:
        return {'status': 'outputs_missing', 'native_receipt': str(receipt)}
    if row.get('status') != 'compiled' or row.get('returncode') != 0:
        return {'status': 'audit_error', 'reason': 'Native receipt does not report a successful compile'}
    products = row.get('products', {})
    if not products or any(not (candidate / name).is_file()
                           or digest(candidate / name) != sha for name, sha in products.items()):
        return {'status': 'audit_error', 'reason': 'Candidate products differ from native receipt hashes'}

    command = row.get('command', [])
    profile = row.get('profile') or row.get('compiler_platform_config')
    try:
        command_profile = command[command.index('--platform-config') + 1]
    except (ValueError, IndexError):
        command_profile = None
    axes = ('memory', 'counter', 'asserts', 'prints', 'ram', 'threading', 'ila')
    selected = {axis: settings.get(axis, '') for axis in axes if settings.get(axis, '')}
    if not profile or profile != command_profile:
        return {'status': 'activation_missing', 'reason': 'Recorded effective profile differs from compiler command'}
    missing = [value for value in selected.values() if value not in profile]
    if missing:
        return {'status': 'activation_missing', 'reason': 'Selected option missing from effective profile',
                'missing_profile_options': missing}
    nic_mode = settings.get('nic_mode', 'normal')
    if '--nic-mode=' + nic_mode not in command:
        return {'status': 'activation_missing', 'reason': 'Selected NIC mode missing from compiler command'}

    evidence = {
        'effective_profile': profile,
        'profile_options': selected,
        'nic_mode_command': '--nic-mode=' + nic_mode,
        'native_receipt': str(receipt),
        'native_receipt_sha256': digest(receipt),
        'candidate_products_sha256': products,
    }
    semantic = {}
    debug_path = candidate / 'post-debug-synthesis-all.json'
    if debug_path.is_file():
        widgets = [item for item in json.loads(debug_path.read_text()) if item.get('widgetClass')]
        for axis, cls in (('asserts', 'midas.widgets.AssertBridgeModule'),
                          ('prints', 'midas.widgets.PrintBridgeModule')):
            if settings.get(axis):
                selected_widgets = [item for item in widgets if item.get('widgetClass') == cls]
                semantic[axis] = {
                    'status': 'observed' if selected_widgets else 'no_widget_observed',
                    'widget_count': len(selected_widgets),
                    'messages_or_ports': sum(len(item.get('widgetConstructorKey', {}).get(
                        'assertMessages' if axis == 'asserts' else 'printPorts', []))
                        for item in selected_widgets),
                }
        evidence['debug_synthesis_sha256'] = digest(debug_path)

    if settings.get('memory'):
        try:
            semantic['memory'] = memory_activation.audit(candidate, settings['memory'], True)
            semantic['memory']['status'] = 'passed'
        except (AssertionError, OSError, ValueError, KeyError) as error:
            return {'status': 'activation_missing', 'reason': 'Selected memory architecture did not verify',
                    'semantic': semantic, 'memory_error': str(error), **evidence}

    counter_audit = None
    if settings.get('counter'):
        counter_audit = audit_diverse_activation.audit(entry)
        # CoSpike uses original Rocket cover annotations too, but it is not in
        # the Tacit/SPI observer inventory. Select representative, reachable
        # TLFIFOFixer events from this exact compiled input and require them in
        # the post-synthesis counter widget before allowing cleanup.
        if (counter_audit.get('status') == 'needs_original_event_selection'
                and case['target'] == 'firechip.chip.FireSimLargeBoomCospikeConfig'):
            input_annotations = json.loads((Path(row['input_dir']) / 'FireSim.anno.json').read_text())
            source_labels = list(dict.fromkeys(
                item.get('label') for item in input_annotations
                if item.get('class') == 'midas.targetutils.AutoCounterFirrtlAnnotation'
                and item.get('coverGenerated')
                and 'TLFIFOFixer' in item.get('target', '') and item.get('label')))
            chosen = [label for label in (
                'COVER FIFOFIXER STALL', 'COVER all sources', 'COVER empty',
                'COVER at least one push', 'COVER at least one pop')
                if label in source_labels]
            debug = json.loads((candidate / 'post-debug-synthesis-all.json').read_text())
            if settings['counter'] == 'WithAutoCounter':
                actual = [event.get('label', '') for widget in debug
                          if widget.get('widgetClass') == 'midas.widgets.AutoCounterBridgeModule'
                          for event in widget.get('widgetConstructorKey', {}).get('eventMetadata', [])]
                missing = [label for label in chosen if not any(
                    name == label or name.endswith('_' + label) for name in actual)]
                active = bool(chosen) and not missing
                counter_audit = {
                    'status': 'passed' if active else 'activation_missing',
                    'expected_events': chosen, 'missing': missing,
                    'actual_event_count': len(actual),
                    'source_annotation_sha256': digest(Path(row['input_dir']) / 'FireSim.anno.json'),
                }
            elif settings['counter'] == 'WithAutoCounterPrintf':
                formats = [port.get('format', '') for widget in debug
                           if widget.get('widgetClass') == 'midas.widgets.PrintBridgeModule'
                           for port in widget.get('widgetConstructorKey', {}).get('printPorts', [])]
                missing = [label for label in chosen if not any(
                    '[AutoCounter] ' + label + ': %d' in fmt for fmt in formats)]
                active = bool(chosen) and not missing
                counter_audit = {
                    'status': 'passed' if active else 'activation_missing',
                    'expected_events': chosen, 'missing': missing,
                    'actual_printf_count': len(formats),
                    'source_annotation_sha256': digest(Path(row['input_dir']) / 'FireSim.anno.json'),
                }
        semantic['counter'] = counter_audit
        if counter_audit.get('status') != 'passed':
            return {'status': 'needs_counter_event_selection', 'semantic': semantic, **evidence}

    evidence['semantic_observations'] = semantic
    evidence['configuration_only_options'] = [axis for axis in ('ram', 'threading', 'ila')
                                               if settings.get(axis)]
    return {'status': 'passed', **evidence}


def main():
    journal = QUEUE / 'results.jsonl'
    output = QUEUE / 'activation-audit.jsonl'
    done = set()
    if output.exists():
        done = {json.loads(line)['case_id'] for line in output.read_text().splitlines()}
    with output.open('a') as stream:
        while True:
            entries = [json.loads(line) for line in journal.read_text().splitlines()]
            for entry in entries:
                if entry.get('event') != 'terminal' or entry['case_id'] in done:
                    continue
                try:
                    result = audit(entry)
                except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
                    result = {'status': 'audit_error', 'reason': str(error)}
                write(stream, {'case_id': entry['case_id'], 'result': result, 'time': time.time()})
                done.add(entry['case_id'])
                if result['status'] not in ('passed', 'not_applicable'):
                    print(entry['case_id'], result['status'], result.get('reason', ''), flush=True)
            time.sleep(5)


if __name__ == '__main__':
    main()

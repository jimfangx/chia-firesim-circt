#!/usr/bin/env python3
"""Record option activation visible before a diverse-sweep compile failure."""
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


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def record(stream, value):
    stream.write(json.dumps(value, separators=(',', ':')) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def inspect(entry):
    case = entry['case']
    settings = case['settings']
    starts_path = QUEUE / 'results.jsonl'
    events = [json.loads(line) for line in starts_path.read_text().splitlines()]
    start = next(x for x in events if x.get('event') == 'started' and x['case_id'] == entry['case_id'])
    cmd = start['command']
    output = Path(cmd[cmd.index('--output') + 1])
    matches = []
    for path in output.glob('rows/*/result.json'):
        try:
            row = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if (row.get('target') == case['target'] and row.get('platform') == case['platform']
                and row.get('settings') == settings):
            matches.append((path, row))
    if len(matches) != 1:
        return {'activation_status': 'incomplete', 'reason': f'Expected one native row receipt, found {len(matches)}'}
    receipt, row = matches[0]
    candidate = receipt.parent / 'candidate'
    profile = row.get('profile', '')
    native_command = row.get('command', [])
    profile_flag = None
    if '--platform-config' in native_command:
        try:
            profile_flag = native_command[native_command.index('--platform-config') + 1]
        except IndexError:
            pass
    selected = {k: v for k, v in settings.items() if v and k != 'nic_mode'}
    profile_options = {k: v in profile for k, v in selected.items()}
    nic_flag = '--nic-mode=' + settings.get('nic_mode', 'normal') in native_command
    profile_ok = bool(profile) and profile == profile_flag and all(profile_options.values()) and nic_flag
    result = {
        'case_id': entry['case_id'], 'index': entry.get('index'),
        'target': case['target'], 'platform': case['platform'], 'settings': settings,
        'compile_status': 'failed', 'native_receipt': str(receipt),
        'native_receipt_sha256': sha(receipt), 'native_command': native_command,
        'compiler_sha256': row.get('compiler_sha256'), 'input_hashes': row.get('inputs'),
        'stderr_tail': row.get('stderr_tail'), 'effective_profile': profile,
        'profile_options_present': profile_options, 'nic_mode_flag_present': nic_flag,
        'profile_verified': profile_ok,
    }
    debug_path = candidate / 'post-debug-synthesis-all.json'
    if debug_path.is_file():
        widgets = [x for x in json.loads(debug_path.read_text()) if x.get('widgetClass')]
        asserts = [x for x in widgets if x.get('widgetClass') == 'midas.widgets.AssertBridgeModule']
        prints = [x for x in widgets if x.get('widgetClass') == 'midas.widgets.PrintBridgeModule']
        ports = [p for x in prints for p in x.get('widgetConstructorKey', {}).get('printPorts', [])]
        result['debug_synthesis_sha256'] = sha(debug_path)
        result['assert_activation'] = {
            'selected': bool(settings.get('asserts')),
            'widget_count': len(asserts),
            'message_count': sum(len(x.get('widgetConstructorKey', {}).get('assertMessages', [])) for x in asserts),
        }
        result['printf_activation'] = {
            'selected': bool(settings.get('prints') or settings.get('counter') == 'WithAutoCounterPrintf'),
            'widget_count': len(prints), 'port_count': len(ports),
            'formats': [p.get('format') for p in ports[:24]],
        }
        result['counter_activation'] = None
        if settings.get('counter'):
            partial_entry = dict(entry, status='compiled')
            counter = audit_diverse_activation.audit(partial_entry)
            if (counter.get('status') == 'needs_original_event_selection'
                    and case['target'] == 'firechip.chip.FireSimLargeBoomCospikeConfig'):
                annotations = json.loads((Path(row['input_dir']) / 'FireSim.anno.json').read_text())
                source_labels = list(dict.fromkeys(
                    x.get('label') for x in annotations
                    if x.get('class') == 'midas.targetutils.AutoCounterFirrtlAnnotation'
                    and x.get('coverGenerated') and 'TLFIFOFixer' in x.get('target', '') and x.get('label')))
                expected = [label for label in (
                    'COVER FIFOFIXER STALL', 'COVER all sources', 'COVER empty',
                    'COVER at least one push', 'COVER at least one pop') if label in source_labels]
                if settings['counter'] == 'WithAutoCounter':
                    actual = [x.get('label', '') for widget in widgets
                              if widget.get('widgetClass') == 'midas.widgets.AutoCounterBridgeModule'
                              for x in widget.get('widgetConstructorKey', {}).get('eventMetadata', [])]
                    missing = [label for label in expected if not any(
                        name == label or name.endswith('_' + label) for name in actual)]
                    counter = {'status': 'passed' if expected and not missing else 'activation_missing',
                               'expected_events': expected, 'missing': missing,
                               'actual_event_count': len(actual),
                               'source_annotation_sha256': sha(Path(row['input_dir']) / 'FireSim.anno.json')}
                elif settings['counter'] == 'WithAutoCounterPrintf':
                    formats = [p.get('format', '') for widget in widgets
                               if widget.get('widgetClass') == 'midas.widgets.PrintBridgeModule'
                               for p in widget.get('widgetConstructorKey', {}).get('printPorts', [])]
                    missing = [label for label in expected if not any(
                        '[AutoCounter] ' + label + ': %d' in fmt for fmt in formats)]
                    counter = {'status': 'passed' if expected and not missing else 'activation_missing',
                               'expected_events': expected, 'missing': missing,
                               'actual_printf_count': len(formats),
                               'source_annotation_sha256': sha(Path(row['input_dir']) / 'FireSim.anno.json')}
            result['counter_activation'] = counter
            counter_ok = counter.get('status') == 'passed'
        else:
            counter_ok = True
        if profile_ok and counter_ok:
            result['activation_status'] = 'activation_verified_before_compile_failure'
        elif not profile_ok:
            result['activation_status'] = 'effective_option_missing'
        else:
            result['activation_status'] = 'counter_activation_incomplete_before_compile_failure'
    else:
        result['activation_status'] = 'pre_synthesis_artifacts_unavailable'
        result['debug_synthesis_sha256'] = None
    return result


def main():
    source = QUEUE / 'results.jsonl'
    output = QUEUE / 'activation-failure-audit.jsonl'
    done = set()
    if output.exists():
        done = {json.loads(x)['case_id'] for x in output.read_text().splitlines()}
    with output.open('a') as stream:
        while True:
            for line in source.read_text().splitlines():
                entry = json.loads(line)
                if (entry.get('event') != 'terminal' or entry.get('status') != 'failed'
                        or entry['case_id'] in done):
                    continue
                if entry.get('summary', {}).get('counts') != {'compile_failed': 1}:
                    value = {'case_id': entry['case_id'], 'index': entry.get('index'),
                             'target': entry['case']['target'], 'compile_status': 'failed',
                             'activation_status': 'not_applicable_before_option_synthesis'}
                else:
                    try:
                        value = inspect(entry)
                    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
                        value = {'case_id': entry['case_id'], 'index': entry.get('index'),
                                 'target': entry['case']['target'], 'compile_status': 'failed',
                                 'activation_status': 'audit_error', 'reason': str(error)}
                record(stream, value)
                done.add(entry['case_id'])
                if value.get('activation_status') not in ('activation_verified_before_compile_failure',
                                                          'not_applicable_before_option_synthesis'):
                    print(value['case_id'], value.get('activation_status'), value.get('reason', ''), flush=True)
            time.sleep(5)


if __name__ == '__main__':
    main()

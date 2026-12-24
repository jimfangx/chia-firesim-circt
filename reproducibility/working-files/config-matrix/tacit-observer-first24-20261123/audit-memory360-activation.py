from pathlib import Path
import collections
import datetime
import hashlib
import json
import subprocess
import sys

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
tools = root / 'sims/firesim/sim/goldengate-circt/tools'
sys.path.insert(0, str(tools))
import verify_resource_headers
sys.path.insert(0, str(root / 'automation/config_matrix'))
import memory_activation

load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


selectionpath = base / 'tacit-observer-inventory-20261123/observer-selection.json'
selection = load(selectionpath)
assert selection['status'] == 'passed_annotation_only_original_event_selection'
targets = {t['target']: t for t in selection['targets']}
rows = [(p, load(p)) for p in sorted(out.glob('rows/*/result.json')) if load(p)['status'] == 'compiled']
assert rows
stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
pins = {str(p): digest(p) for p in [Path(__file__), Path(memory_activation.__file__), selectionpath, tools / 'verify_resource_headers.py', tools / 'verify_blackboxes.py']}
record = dict(status='running', input_sha256=pins, rows=[],
              scope='Finished successful original Tacit counter/assertion cells only. Verify actual native inputs/products, SDK headers, resource bytes, exact15original source events in CSV or Printf payloads, original half-rate clock metadata and nonempty synthesized assertions. Selection preserves original hardware and event semantics separately; no full24/360, runtime, full RTL consumer or wholematrix pass inferred.',
              full_matrix_complete=False)
receiptpath = out / ('memory360-activation-' + stamp + '.json')
assert not receiptpath.exists()


def save():
    assert all(digest(p) == sha for p, sha in pins.items())
    receiptpath.write_text(json.dumps(record, indent=2) + '\n')


save()
command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(out),
           '--output', str(out / 'sdk360'), '--probe', str(base / 'lbp32/header-probe.cc')]
with (out / ('SDK360-' + stamp + '.log')).open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
for path, row in rows:
    assert row['returncode'] == 0 and row['compiler_sha256'] == digest(row['command'][0])
    source = Path(row['input_dir'])
    candidate = path.parent / 'candidate'
    for p, sha in [(source / name, h) for name, h in row['inputs'].items()] + [(candidate / name, h) for name, h in row['products'].items()]:
        assert digest(p) == sha
    sdkpath = out / 'sdk360' / row['row_id'] / 'result.json'
    sdk = load(sdkpath)
    assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(path)
    assert all(digest(p) == sha for p, sha in sdk['input_sha256'].items())
    resourcepath = out / 'memory360-resource-audits' / (row['row_id'] + '.json')
    if resourcepath.exists():
        resources = load(resourcepath)
        assert resources['status'] == 'passed' and all(digest(p) == sha for p, sha in resources['input_sha256'].items())
    else:
        resources = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
        assert resources['status'] == 'passed', resources['errors']
        resourcepath.parent.mkdir(exist_ok=True)
        resourcepath.write_text(json.dumps(resources, indent=2) + '\n')
    memory = memory_activation.audit(candidate, row['settings']['memory'])
    memorypath = out / 'memory360-resource-audits' / (row['row_id'] + '-memory.json')
    assert not memorypath.exists()
    memorypath.write_text(json.dumps(memory, indent=2) + '\n')
    pins[str(memorypath)] = digest(memorypath)
    debugpath = candidate / 'post-debug-synthesis-all.json'
    widgets = [a for a in load(debugpath) if 'widgetClass' in a]
    csv = [a for a in widgets if a['widgetClass'] == 'midas.widgets.AutoCounterBridgeModule']
    prints = [a for a in widgets if a['widgetClass'] == 'midas.widgets.PrintBridgeModule']
    assert len(csv) == int(row['settings']['counter'] == 'WithAutoCounter')
    assert len(prints) == int(row['settings']['counter'] == 'WithAutoCounterPrintf')
    selected = targets[row['target']]['selected_event_annotations']
    expected = {a['label']: a for a in selected}
    assert len(expected) == len(selected) == 15
    if csv:
        events = csv[0]['widgetConstructorKey']['eventMetadata']
        assert len(events) == 15
        seen = set()
        for event in events:
            names = [name for name in expected if event['label'].endswith('_' + name)]
            assert len(names) == 1 and names[0] not in seen
            name = names[0]
            seen.add(name)
            original = expected[name]
            assert event['width'] == 1 and event['description'] == original['description'] and event['opType'] == original['opType']
        assert seen == set(expected)
    if prints:
        ports = prints[0]['widgetConstructorKey']['printPorts']
        expected_formats = {'[AutoCounter] ' + label + ': %d' + r'\n' for label in expected}
        assert len(ports) == 15 and {p['format'] for p in ports} == expected_formats
        assert all(p['ports'] == [{'enable': 'UInt<1>'}, {'args_0': 'UInt<64>'}] for p in ports)
    assertion_messages = sum(len(a['widgetConstructorKey']['assertMessages']) for a in widgets if a['widgetClass'] == 'midas.widgets.AssertBridgeModule')
    assert bool(assertion_messages) == bool(row['settings']['asserts'])
    clock = None
    if csv or prints:
        finalpath = candidate / 'post-host-clock-wiring-all.json'
        kind = 'midas.widgets.AutoCounterBridgeModule' if csv else 'midas.widgets.PrintBridgeModule'
        clocks = [a['clockInfo'] for a in load(finalpath) if a.get('widgetClass') == kind]
        assert len(clocks) == 1
        clock = clocks[0]
        assert clock['multiplier'] == 1 and clock['divisor'] == 2
        original = [a for a in load(source / 'FireSim.anno.json') if a.get('widgetClass') == 'midas.widgets.ClockBridgeModule']
        assert len(original) == 1 and clock in original[0]['widgetConstructorKey']['clocks']
        pins[str(finalpath)] = digest(finalpath)
    pins.update({str(p): digest(p) for p in [path, sdkpath, resourcepath, debugpath]})
    record['rows'].append(dict(target=row['target'], platform=row['platform'], settings=row['settings'], row_id=row['row_id'],
                               native_receipt_sha256=digest(path), SDK_receipt_sha256=digest(sdkpath),
                               resource_audit_sha256=digest(resourcepath), memory_architecture_proof=str(memorypath), CSV_events=15 if csv else 0,
                               Printf_events=15 if prints else 0, assertion_messages=assertion_messages,
                               original_half_rate_clock=clock))
    save()
    print(row['target'], row['platform'], row['settings']['counter'], row['settings']['asserts'], 'activation/SDK/resources passed', flush=True)
record.update(status='passed_finished_Tacit_memory_counter_assertion_activation_SDK_and_resource_cells', verified_rows=len(record['rows']))
save()
print(record['status'], len(record['rows']), 'actual cells', flush=True)

from pathlib import Path
import collections
import hashlib
import itertools
import json

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
hashes = {}


def digest(path):
    path = str(Path(path).resolve())
    if path not in hashes:
        h = hashlib.sha256()
        with Path(path).open('rb') as stream:
            for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
                h.update(block)
        hashes[path] = h.hexdigest()
    return hashes[path]


launch = load(out / 'launch.json')
assert launch['all24_actual_rows_compiled']
products = load(out / 'product-verification.json')
assert products['status'] == 'passed_all24_Tacit_counter_assertion_native_SDK_resources_full_RTL_consumers'
assert len(products['cases']) == 24 and all(c['status'] == 'passed' and c['returncode'] == 0 and not c['error_lines'] for c in products['cases'])
assert all(digest(p) == sha for p, sha in products['input_sha256'].items())
activations = []
for p in sorted(out.glob('activation-*.json')):
    j = load(p)
    if j['status'] == 'passed_finished_Tacit_counter_assertion_activation_SDK_and_resource_cells' and j.get('verified_rows') == 24:
        activations.append((p, j))
assert activations
activationpath, activation = activations[-1]
assert all(digest(p) == sha for p, sha in activation['input_sha256'].items())
disabledpath = out / 'disabled-identity-verification.json'
disabled = load(disabledpath)
assert disabled['status'] == 'passed_finished_disabled_counter_RTL_SDK_payload_and_exact_metadata_identity'
assert disabled['verified_rows'] == 4
assert all(digest(p) == sha for p, sha in disabled['input_sha256'].items())
selectionpath = base / 'tacit-observer-inventory-20261123/observer-selection.json'
selection = load(selectionpath)
assert selection['status'] == 'passed_annotation_only_original_event_selection'
assert all(digest(p) == sha for p, sha in selection['input_sha256'].items())
targets = {t['target'] for t in selection['targets']}
assert len(targets) == 2 and all(t['selected_original_event_count'] == 15 for t in selection['targets'])
expected = set(itertools.product(targets, ['f2', 'vitis'], ['', 'WithAutoCounter', 'WithAutoCounterPrintf'], ['', 'WithSynthAsserts']))
assert len(expected) == 24
seen = set()
counts = collections.Counter()
rows = []
for entry in activation['rows']:
    p = out / 'rows' / entry['row_id'] / 'result.json'
    row = load(p)
    assert digest(p) == entry['native_receipt_sha256']
    assert row['status'] == 'compiled' and row['returncode'] == 0
    assert digest(row['command'][0]) == row['compiler_sha256'] == launch['compiler']['sha256']
    s = row['settings']
    key = (row['target'], row['platform'], s['counter'], s['asserts'])
    assert key in expected and key not in seen
    seen.add(key)
    assert not any(v for k, v in s.items() if k not in ['counter', 'asserts', 'nic_mode']) and s['nic_mode'] == 'normal'
    source, candidate = Path(row['input_dir']), p.parent / 'candidate'
    for name, sha in row['inputs'].items():
        assert digest(source / name) == sha
    for name, sha in row['products'].items():
        assert digest(candidate / name) == sha
    sdkpath = out / 'sdk' / row['row_id'] / 'result.json'
    sdk = load(sdkpath)
    assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(p)
    assert digest(sdkpath) == entry['SDK_receipt_sha256']
    assert all(digest(p) == sha for p, sha in sdk['input_sha256'].items())
    resourcespath = out / 'resource-audits' / (row['row_id'] + '.json')
    resources = load(resourcespath)
    assert resources['status'] == 'passed' and not resources['errors']
    assert digest(resourcespath) == entry['resource_audit_sha256']
    assert all(digest(p) == sha for p, sha in resources['input_sha256'].items())
    debug = [a for a in load(candidate / 'post-debug-synthesis-all.json') if 'widgetClass' in a]
    csv = [a for a in debug if a['widgetClass'] == 'midas.widgets.AutoCounterBridgeModule']
    prints = [a for a in debug if a['widgetClass'] == 'midas.widgets.PrintBridgeModule']
    assert len(csv) == int(s['counter'] == 'WithAutoCounter') and len(prints) == int(s['counter'] == 'WithAutoCounterPrintf')
    assert sum(len(a['widgetConstructorKey']['eventMetadata']) for a in csv) == entry['CSV_events'] == 15 * bool(csv)
    assert sum(len(a['widgetConstructorKey']['printPorts']) for a in prints) == entry['Printf_events'] == 15 * bool(prints)
    assertion_messages = sum(len(a['widgetConstructorKey']['assertMessages']) for a in debug if a['widgetClass'] == 'midas.widgets.AssertBridgeModule')
    assert assertion_messages == entry['assertion_messages'] and bool(assertion_messages) == bool(s['asserts'])
    if csv or prints:
        assert entry['original_half_rate_clock']['multiplier'] == 1 and entry['original_half_rate_clock']['divisor'] == 2
    case = next(c for c in products['cases'] if c['row_id'] == row['row_id'])
    lintpath = out / 'full-RTL-audits' / row['row_id'] / 'full-synthesis-lint.log'
    assert digest(lintpath) == case['log_sha256']
    assert 'FPGATop' in case['command'] and '-DSYNTHESIS' in case['command']
    assert not any(arg.startswith('-Wno-') and arg != '-Wno-fatal' for arg in case['command'])
    digest(candidate / 'post-debug-synthesis-all.json')
    counts.update(CSV_cells=bool(csv), Printf_cells=bool(prints), assertion_cells=bool(s['asserts']))
    rows.append(dict(row_id=row['row_id'], target=row['target'], platform=row['platform'], settings=s,
                     native_receipt_sha256=digest(p), SDK_receipt_sha256=digest(sdkpath),
                     CSV_events=entry['CSV_events'], Printf_events=entry['Printf_events'],
                     assertion_messages=assertion_messages, full_RTL_consumer_returncode=0))
assert seen == expected and dict(counts) == {'CSV_cells': 8, 'Printf_cells': 8, 'assertion_cells': 12}
for p in [Path(__file__), out / 'launch.json', out / 'product-verification.json', activationpath, disabledpath, selectionpath]:
    digest(p)
record = dict(status='passed_independent_all24_Tacit_counter_assertion_cells_native_SDK_resources_full_RTL_and_activation_audit',
              input_sha256=hashes, rows=rows, verified_cells=24, activation=dict(counts),
              compiler_sha256=launch['compiler']['sha256'], activation_proof=str(activationpath),
              scope='Exactly2originalTacit xF2/Vitis x3counter x2assert modes. Original15events/target selected without hardware edits; all native/SDK/resources/fullRTLconsumers and nonempty CSV/Printf/assertion payloads verified, both counter modes retain original half-rate clock. Four disabled cases preserve complete RTL/header/collateral bytes, exact resource unit bytes/order and only explicit retained selector/label metadata deltas. No15memory360grid, otheraxes/platforms, target runtime/FPGA or wholematrix completion inferred.',
              full_matrix_complete=False)
(out / 'all24-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(hashes), 'artifacts', flush=True)

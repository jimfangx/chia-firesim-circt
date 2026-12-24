from pathlib import Path
import collections
import copy
import hashlib
import json

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
selectionpath = base / 'tacit-observer-inventory-20261123/observer-selection.json'
selection = load(selectionpath)
targets = {t['target']: t for t in selection['targets']}
baselines = {}
for directory in [base / 'tacit-current-platform-baselines-20261123/rocket',
                  base / 'tacit-current-platform-baselines-20261123/shuttle-other8',
                  base / 'tacit-shuttle-context-native-20261123/fixed']:
    for p in directory.glob('rows/*/result.json'):
        row = load(p)
        key = (row['target'], row['platform'])
        assert key not in baselines
        baselines[key] = (p, row)
canonical = lambda rows: collections.Counter(json.dumps(r, sort_keys=True, separators=(',', ':')) for r in rows)
cases = []
for path in sorted(out.glob('rows/*/result.json')):
    row = load(path)
    if row['status'] != 'compiled' or row['settings']['counter'] or row['settings']['asserts']:
        continue
    referencepath, reference = baselines[(row['target'], row['platform'])]
    assert row['settings'] == reference['settings']
    assert row['compiler_sha256'] == reference['compiler_sha256'] and row['frontend_sha256'] == reference['frontend_sha256']
    assert set(row['products']) == set(reference['products'])
    before, after = referencepath.parent / 'candidate', path.parent / 'candidate'
    byte_identical = []
    for name in row['products']:
        assert D(after / name) == row['products'][name] and D(before / name) == reference['products'][name]
        if name not in ['post-bridge-extraction-all.json', 'firrtl_black_box_resource_files.f']:
            assert row['products'][name] == reference['products'][name], (row['target'], row['platform'], name)
            byte_identical.append(name)
    original = load(before / 'post-bridge-extraction-all.json')
    expected = copy.deepcopy(original)
    changes = {c['target']: c for c in targets[row['target']]['duplicate_label_changes']}
    matched = 0
    for item in expected:
        if item.get('class') == 'midas.targetutils.AutoCounterFirrtlAnnotation' and item.get('target') in changes:
            change = changes[item['target']]
            assert item['label'] == change['before']
            item['label'] = change['after']
            matched += 1
    assert matched == len(changes) == 15
    expected.append({'class': 'midas.targetutils.AutoCounterCoverModuleFirrtlAnnotation', 'target': '~FireSim|TLFIFOFixer'})
    assert canonical(expected) == canonical(load(after / 'post-bridge-extraction-all.json'))
    units = []
    for directory in [before, after]:
        entries = []
        for line in (directory / 'firrtl_black_box_resource_files.f').read_text().splitlines():
            p = Path(line)
            if not p.is_absolute():
                p = directory / p
            assert p.resolve().parent == directory.resolve()
            entries.append((p.name, D(p)))
        units.append(entries)
    assert units[0] == units[1]
    cases.append(dict(target=row['target'], platform=row['platform'],
                      native_receipt_sha256=D(path), baseline_receipt_sha256=D(referencepath),
                      byte_identical_native_RTL_SDK_and_collateral=byte_identical,
                      resource_unit_bytes_and_order_identical=units[0],
                      only_retained_annotation_changes='Exact15original label suffixes and one original module selector; all other annotation objects identical'))
record = dict(status='passed_finished_disabled_counter_RTL_SDK_payload_and_exact_metadata_identity',
              input_sha256={str(p): D(p) for p in [Path(__file__), selectionpath]}, verified_rows=len(cases), cases=cases,
              scope='Finished disabled counter/assertion original Tacit F2/Vitis cells only. Exact complete RTL/header/collateral byte identity; ordered resource lists differ only verified local paths to byte-identical same units. Retained annotations differ only exact predeclared15label disambiguations and selector, preserving all other metadata. No claim for pending rows, active instrumentation, RAM/other axes, runtime or fullmatrix.',
              full_matrix_complete=False)
(out / 'disabled-identity-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(cases), 'actual disabled cells', flush=True)

from pathlib import Path
import hashlib, json, sys, zipfile

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
from classfile_inventory import Reader

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
tested = root / '.local/config-matrix/standalone-llc-frontend-20261122/frontend.jar'
rebuilt = out / 'repaired/frontend.jar'
old_source = root / '.local/config-matrix/custom-chiptop-key-repair-20261122/repaired-source/CustomChipTop.scala'
new_source = out / 'repaired/source/CustomChipTop.scala'
assert old_source.read_bytes() == new_source.read_bytes()
replacements = [(str(p).encode(), b'@CUSTOM_SOURCE@') for p in [old_source, new_source]]
replacements += [(str(p.relative_to(root)).encode(), b'@CUSTOM_SOURCE@') for p in [old_source, new_source]]
replacements.sort(key=lambda p: len(p[0]), reverse=True)

def class_tokens(data):
    r = Reader(data)
    header, count = r.take(8), r.u2()
    tokens, index, normalized = [(header.hex(), count)], 1, 0
    while index < count:
        tag = r.u1()
        if tag == 1:
            value = r.take(r.u2())
            before = value
            for source, token in replacements:
                value = value.replace(source, token)
            normalized += before != value
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            value = r.take(4)
        elif tag in (5, 6):
            value = r.take(8)
            index += 1
        elif tag in (7, 8, 16, 19, 20):
            value = r.take(2)
        elif tag == 15:
            value = r.take(3)
        else:
            raise ValueError('Unknown class constant tag: ' + str(tag))
        tokens.append((tag, value.hex()))
        index += 1
    # Method code, fields, signatures, interfaces and all non-constant-pool
    # attributes must match exactly. Only the two known SourceInfo filenames
    # may differ in UTF8 constants; no class file is rewritten.
    tokens.append(r.take(len(data) - r.position).hex())
    return tokens, normalized

identical, location_only, different = [], [], []
with zipfile.ZipFile(tested) as a, zipfile.ZipFile(rebuilt) as b:
    assert set(a.namelist()) == set(b.namelist())
    for name in a.namelist():
        left, right = a.read(name), b.read(name)
        if left == right:
            identical.append(name)
        elif name.endswith('.class'):
            x, nx = class_tokens(left)
            y, ny = class_tokens(right)
            if x == y and nx and ny:
                location_only.append(name)
            else:
                different.append(name)
        else:
            different.append(name)
record = {'status': 'passed' if not different else 'differences_found',
          'tested_frontend': str(tested), 'tested_frontend_sha256': sha(tested),
          'canonical_frontend': str(rebuilt), 'canonical_frontend_sha256': sha(rebuilt),
          'byte_identical_entries': len(identical),
          'known_source_location_only_class_entries': location_only,
          'other_differences': different,
          'inputs': {str(p): sha(p) for p in [old_source, new_source, Path(__file__)]},
          'scope': 'Reproducible combined frontend builder versus the separately tested layered frontend. Every archive entry identical or class constant-pool SourceInfo filename only; exact method bytes, types, fields, interfaces and attributes required. Actual native execution receipts retain their original frontend epoch; this certificate does not relabel or add native passes.',
          'full_matrix_complete': False}
(out / 'tested-frontend-comparison.json').write_text(json.dumps(record, indent=2) + '\n')
print('Canonical frontend:', len(identical), 'identical entries;', len(location_only), 'known source-location-only classes;', len(different), 'other differences', flush=True)
assert not different, different

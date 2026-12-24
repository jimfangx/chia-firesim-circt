from pathlib import Path
import hashlib, json
root = Path.cwd(); work = root / '.local/config-matrix/multi-uart'
def load(p): return json.loads(Path(p).read_text())
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()
rows = []
for p in (work / 'regressions').glob('*/result.json'):
    d = load(p); ref = Path(d['reference_receipt']); original = load(ref)
    assert sha(ref) == d['reference_receipt_sha256'] and d['returncode'] == 0
    assert original['inputs'] == d['inputs']
    src = Path(d['source_receipt']); assert sha(src) == d['source_receipt_sha256']
    for name, expected in d['inputs'].items(): assert sha(src.parent / name) == expected
    assert d['products'].keys() == original['products'].keys()
    identical = 0; relocated = 0
    for name, expected in d['products'].items():
        current = p.parent / 'candidate' / name; before = ref.parent / 'candidate' / name
        assert sha(current) == expected and sha(before) == original['products'][name]
        if expected == original['products'][name]: identical += 1; continue
        assert name == 'firrtl_black_box_resource_files.f', (p.parent.name,name)
        contents = lambda q: [(Path(line).name, sha(Path(line))) for line in q.read_text().splitlines() if line.strip()]
        assert contents(current) == contents(before)
        relocated += 1
    rows.append({'target':d['target'],'platform':d['platform'],'settings':d['settings'],
                 'receipt':str(p),'receipt_sha256':sha(p),'reference_receipt':str(ref),'reference_receipt_sha256':sha(ref),
                 'compiler_sha256':d['compiler_sha256'],'reference_compiler_sha256':original['compiler_sha256'],
                 'identical_products':identical,'relocated_resource_lists':relocated})
assert len(rows) == 8
record = {'passed':True,'pairs':8,'identical_products':sum(x['identical_products'] for x in rows),
          'relocated_resource_lists':sum(x['relocated_resource_lists'] for x in rows),'rows':rows}
(work / 'regression-identity.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:v for k,v in record.items() if k != 'rows'}))

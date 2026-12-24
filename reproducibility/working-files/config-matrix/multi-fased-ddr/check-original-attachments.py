from pathlib import Path
import datetime
import hashlib
import json
import subprocess

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-ddr'
old = root / '.local/config-matrix/multi-fased-headers/validated/progress'
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
native = json.loads((work / 'native-test.json').read_text())
assert sha(native['path']) == native['sha256']
rows = []
for receipt in sorted(old.glob('*/result.json')):
    d = json.loads(receipt.read_text())
    if not d['settings']['memory'].startswith(('FCFS', 'FRFCFS')): continue
    snapshot = receipt.parent / 'candidate/post-fame-fased-write-egress.mlir'
    assert sha(snapshot) == d['debug_snapshots'][snapshot.name]
    directory = work / 'original-attachments' / d['name']
    directory.mkdir(parents=True, exist_ok=True)
    output, report = directory / 'attached.mlir', directory / 'verification.json'
    command = [native['path'], '--attach', str(snapshot), str(output), str(report)]
    with (directory / 'native.log').open('w') as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    row = dict(name=d['name'], command=command, returncode=result.returncode,
        native_sha256=native['sha256'], source_snapshot_sha256=sha(snapshot),
        original_receipt=str(receipt), original_receipt_sha256=sha(receipt))
    if result.returncode == 0:
        proof = json.loads(report.read_text())
        assert proof['passed']
        row.update(report=str(report), report_sha256=sha(report), attached_sha256=sha(output),
            models=proof['models'], helper_body_replays=proof['helper_body_replays'], wrapper_leaf_routes=proof['wrapper_leaf_routes'])
    (directory / 'result.json').write_text(json.dumps(row, indent=2) + '\n')
    rows.append(row); print(d['name'], result.returncode, row.get('models'), flush=True)
    assert result.returncode == 0
assert len(rows) == 5 and sum(r['models'] for r in rows) == 16
record = dict(passed=True, completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    original_ddr_cases=5, original_ddr_models=16, native_sha256=native['sha256'],
    exact_helper_body_replays=sum(r['helper_body_replays'] for r in rows),
    wrapper_leaf_routes=sum(r['wrapper_leaf_routes'] for r in rows), rows=rows,
    scope='Original full write-egress snapshots advance through per-model DDR timing attachment, retain all original operations and constructor order, and match isolated per-constructor helper bodies and every model wrapper leaf. Full compiler/MMIO and source RTL validation are separate checks.')
(work / 'original-attachment-verification.json').write_text(json.dumps(record, indent=2) + '\n')

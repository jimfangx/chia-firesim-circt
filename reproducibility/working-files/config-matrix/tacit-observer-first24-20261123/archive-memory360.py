"""Retain every published/proof input; verify archives before removing copies."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tarfile
import time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
tools = root / 'sims/firesim/sim/goldengate-circt/tools'
sys.path.insert(0, str(tools))
import verify_resource_headers

load = lambda p: json.loads(Path(p).read_text())


def stream_digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
        h.update(block)
    return h.hexdigest()


def digest(path):
    with Path(path).open('rb') as stream:
        return stream_digest(stream)


while not (out / 'all24-verification.json').exists():
    time.sleep(5)
parent = load(out / 'all24-verification.json')
assert parent['verified_cells'] == 24
assert all(digest(p) == h for p, h in parent['input_sha256'].items())
original = {r['row_id'] for r in parent['rows']}
record = dict(status='running', rows=[], producer_sha256=digest(__file__),
              scope='Only new successful non-baseline-memory Tacit360 rows. Actual SDK and original resource audits precede per-member verified archival. Preserve every native product, SDK/resource input, activation and final-clock metadata. First24 sealed audit rows are untouched. Archival is not a full RTL, memory activation, runtime or wholematrix pass.',
              full_matrix_complete=False)
proofpath = out / 'memory360-archive-verification.json'
assert not proofpath.exists()
seen = set()
while True:
    try:
        launch = load(out / 'memory360-launch.json')
    except (FileNotFoundError, json.JSONDecodeError):
        time.sleep(5)
        continue
    terminal = launch['status'] == 'native_terminal_pending_actual360_row_and_product_audits'
    pending = []
    for p in out.glob('rows/*/result.json'):
        j = load(p)
        if j['status'] == 'compiled' and j['row_id'] not in original | seen:
            pending.append((p, j))
    if pending:
        command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'),
                   '--results', str(out), '--output', str(out / 'sdk-archive360'),
                   '--probe', str(root / '.local/config-matrix/lbp32/header-probe.cc')]
        with (out / 'memory360-archive-SDK.log').open('a') as log:
            run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
        assert run.returncode == 0
    for receipt, row in pending:
        candidate, source = receipt.parent / 'candidate', Path(row['input_dir'])
        assert row['returncode'] == 0 and digest(row['command'][0]) == row['compiler_sha256']
        assert all(digest(candidate / n) == h for n, h in row['products'].items())
        assert all(digest(source / n) == h for n, h in row['inputs'].items())
        sdkpath = out / 'sdk-archive360' / row['row_id'] / 'result.json'
        sdk = load(sdkpath)
        assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(receipt)
        assert all(digest(p) == h for p, h in sdk['input_sha256'].items())
        resources = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
        assert resources['status'] == 'passed', resources['errors']
        resourcepath = receipt.parent / 'archive-resource-verification.json'
        assert not resourcepath.exists()
        resourcepath.write_text(json.dumps(resources, indent=2) + '\n')
        protected = {(candidate / n).resolve() for n in row['products']}
        protected |= {Path(p).resolve() for p in sdk['input_sha256']}
        protected |= {Path(p).resolve() for p in resources['input_sha256']}
        protected |= {candidate / 'post-debug-synthesis-all.json', candidate / 'post-host-clock-wiring-all.json'}
        files = [p for p in candidate.iterdir() if p.is_file() and not p.is_symlink()
                 and p.resolve() not in protected and p.name.startswith('post-')
                 and p.suffix in ['.json', '.fir', '.mlir']]
        archive = receipt.parent / 'unpublished-intermediates.tar.gz'
        assert files and not archive.exists()
        members = {p.name: digest(p) for p in files}
        size = sum(p.stat().st_size for p in files)
        with tarfile.open(archive, 'w:gz', compresslevel=1) as tar:
            for p in files:
                tar.add(p, arcname=p.name, recursive=False)
        with tarfile.open(archive, 'r:gz') as tar:
            assert {m.name for m in tar.getmembers()} == set(members)
            for name, sha in members.items():
                assert stream_digest(tar.extractfile(name)) == sha
        proof = dict(status='archived_verified_unpublished_intermediates', members=members,
                     archive_sha256=digest(archive), original_bytes=size, archive_bytes=archive.stat().st_size,
                     native_receipt_sha256=digest(receipt), SDK_receipt_sha256=digest(sdkpath),
                     resource_audit_sha256=digest(resourcepath))
        (receipt.parent / 'unpublished-archive.json').write_text(json.dumps(proof, indent=2) + '\n')
        for p in files:
            assert p.resolve() not in protected and digest(p) == members[p.name]
            p.unlink()
        assert all(digest(candidate / n) == h for n, h in row['products'].items())
        assert all(digest(p) == h for p, h in sdk['input_sha256'].items())
        assert all(digest(p) == h for p, h in resources['input_sha256'].items())
        record['rows'].append(dict(row_id=row['row_id'], archive=str(archive), **proof))
        seen.add(row['row_id'])
        proofpath.write_text(json.dumps(record, indent=2) + '\n')
        print(row['row_id'], 'verified archive; reclaimed', size - archive.stat().st_size, flush=True)
    if terminal:
        break
    time.sleep(10)
record.update(status='passed_verified_archival_of_finished_new_Tacit360_rows', verified_rows=len(seen))
proofpath.write_text(json.dumps(record, indent=2) + '\n')

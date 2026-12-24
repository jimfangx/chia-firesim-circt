from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import sys
import tarfile

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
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


stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
record = dict(status='running', rows=[], started_UTC=stamp,
              producer_sha256=digest(Path(__file__)),
              scope='Sidecar for the eight completed original Radiance platform rows. The terminal Nitefury capacity rejection is retained separately; it is not compiled or archived here. Check actual native products/inputs, SDK headers/constructors and exact retained resources. Archive only unpublished intermediate dumps after member-by-member verification, retaining every product/SDK dependency/debug activation snapshot. No pending rows, full RTL consumer, option/runtime/FPGA or wholematrix pass inferred.',
              full_matrix_complete=False)
recordpath = out / ('batch-' + stamp + '.json')
assert not recordpath.exists()


def save():
    recordpath.write_text(json.dumps(record, indent=2) + '\n')


save()
for name in ['radiance-other9']:
    directory = base / 'radiance-current-other9-platform-baselines-20261122'
    rows = [(p, load(p)) for p in sorted(directory.glob('rows/*/result.json')) if load(p)['status'] == 'compiled']
    if not rows:
        continue
    command = ['python3', str(root / 'automation/config_matrix/verify_sdk.py'), '--results', str(directory),
               '--output', str(out / 'sdk'), '--probe', str(base / 'lbp32/header-probe.cc')]
    with (out / (stamp + '-' + name + '-SDK.log')).open('w') as log:
        run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    assert run.returncode == 0
    for receipt, row in rows:
        candidate = receipt.parent / 'candidate'
        source = Path(row['input_dir'])
        assert row['returncode'] == 0 and digest(row['command'][0]) == row['compiler_sha256']
        for n, sha in row['products'].items():
            assert digest(candidate / n) == sha
        for n, sha in row['inputs'].items():
            assert digest(source / n) == sha
        sdkpath = out / 'sdk' / row['row_id'] / 'result.json'
        sdk = load(sdkpath)
        assert sdk['returncode'] == 0 and sdk['compiler_receipt_sha256'] == digest(receipt)
        assert all(digest(p) == sha for p, sha in sdk['input_sha256'].items())
        auditpath = out / (row['row_id'] + '-resources.json')
        if auditpath.exists():
            audit = load(auditpath)
            assert audit['status'] == 'passed' and all(digest(p) == sha for p, sha in audit['input_sha256'].items())
        else:
            audit = verify_resource_headers.audit(source / 'FireSim.fir', source / 'FireSim.anno.json', candidate)
            assert audit['status'] == 'passed', audit['errors']
            auditpath.write_text(json.dumps(audit, indent=2) + '\n')
        protected = {(candidate / n).resolve() for n in row['products']}
        protected |= {Path(p).resolve() for p in sdk['input_sha256']}
        protected |= {Path(p).resolve() for p in audit['input_sha256']}
        protected |= {candidate / 'post-debug-synthesis-all.json', candidate / 'post-bridge-extraction-all.json', candidate / 'post-host-clock-wiring-all.json'}
        files = [p for p in candidate.iterdir() if p.is_file() and not p.is_symlink()
                 and p.resolve() not in protected and p.name.startswith('post-')
                 and p.suffix in ['.fir', '.mlir', '.json']]
        archive = receipt.parent / 'unpublished-intermediates.tar.gz'
        archiveproof = receipt.parent / 'unpublished-archive.json'
        if archiveproof.exists():
            archived = load(archiveproof)
            assert not files
            assert digest(archive) == archived['archive_sha256']
            assert digest(receipt) == archived['native_receipt_sha256']
            assert digest(sdkpath) == archived['SDK_receipt_sha256']
        elif files:
            assert not archive.exists()
            members = {p.name: digest(p) for p in files}
            original_bytes = sum(p.stat().st_size for p in files)
            with tarfile.open(archive, 'w:gz', compresslevel=1) as tar:
                for p in files:
                    tar.add(p, arcname=p.name, recursive=False)
            with tarfile.open(archive, 'r:gz') as tar:
                assert {m.name for m in tar.getmembers()} == set(members)
                for member, sha in members.items():
                    assert stream_digest(tar.extractfile(member)) == sha
            archived = dict(status='archived_verified_unpublished_intermediates', members=members,
                            archive_sha256=digest(archive), native_receipt_sha256=digest(receipt),
                            SDK_receipt_sha256=digest(sdkpath), resource_audit_sha256=digest(auditpath),
                            original_bytes=original_bytes, archive_bytes=archive.stat().st_size)
            archiveproof.write_text(json.dumps(archived, indent=2) + '\n')
            for p in files:
                assert p.resolve() not in protected and digest(p) == members[p.name]
                p.unlink()
        for n, sha in row['products'].items():
            assert digest(candidate / n) == sha
        assert all(digest(p) == sha for p, sha in sdk['input_sha256'].items())
        assert all(digest(p) == sha for p, sha in audit['input_sha256'].items())
        record['rows'].append(dict(target=row['target'], platform=row['platform'], row_id=row['row_id'],
                                   native_receipt_sha256=digest(receipt), SDK_receipt_sha256=digest(sdkpath),
                                   resource_audit_sha256=digest(auditpath),
                                   archive_proof=str(archiveproof) if archiveproof.exists() else None))
        save()
        print(row['target'], row['platform'], 'native/SDK/resources and retained bytes passed', flush=True)
record['status'] = 'passed_partial_finished_native_SDK_resource_rows_and_verified_unpublished_archives'
save()
print(record['status'], len(record['rows']), 'actual rows', flush=True)

from pathlib import Path
import hashlib
import json
import tarfile

base = Path('/scratch/jfx/fsim-circt/.local/config-matrix')
out = Path(__file__).resolve().parent
directory = base / 'spi-cs-observer-20261122'
load = lambda p: json.loads(Path(p).read_text())


def stream_digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
        h.update(block)
    return h.hexdigest()


def digest(path):
    with Path(path).open('rb') as stream:
        return stream_digest(stream)


auditpath = base / 'spi-all540-final-audit-20261122/verification.json'
audit = load(auditpath)
assert audit['status'] == 'passed_independent_all540_SPI_memory_counter_assertion_F2_Vitis_native_SDK_resources_activation_audit'
assert audit['verified_rows'] == 540
summary = load(directory / 'summary.json')
sdk = load(directory / 'sdk/verification.json')
assert summary['selection_complete'] and summary['counts'] == {'compiled': 540}
assert sdk['status'] == 'passed' and sdk['verified_rows'] == 540
pins = {str(p): digest(p) for p in [Path(__file__), auditpath, directory / 'summary.json', directory / 'sdk/verification.json']}
protected_audit = {Path(p).resolve() for p in audit['input_sha256']}
record = dict(status='running', input_sha256=pins, rows=[],
              scope='Verify and archive unpublished intermediate dumps from the finished audited540SPI cells. Preserve every native product, SDK dependency, independent-audit input, source input, result receipt and debug activation snapshot. Archive every selected byte and verify member hashes before removing redundant uncompressed copies. No new matrix pass inferred.',
              full_matrix_complete=False)


def save():
    (out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')


save()
for receipt in sorted(directory.glob('rows/*/result.json')):
    row = load(receipt)
    sdkpath = directory / 'sdk' / row['row_id'] / 'result.json'
    sdkrow = load(sdkpath)
    assert row['status'] == 'compiled' and sdkrow['returncode'] == 0
    assert sdkrow['compiler_receipt_sha256'] == digest(receipt)
    candidate = receipt.parent / 'candidate'
    protected = protected_audit | {Path(p).resolve() for p in sdkrow['input_sha256']}
    protected |= {(candidate / p).resolve() for p in row['products']}
    files = [p for p in candidate.iterdir() if p.is_file() and p.resolve() not in protected
             and p.name != 'post-debug-synthesis-all.json' and p.name.startswith('post-')
             and (p.suffix in ['.fir', '.mlir'] or p.name.endswith('-all.json'))]
    if not files:
        continue
    archive = receipt.parent / 'unpublished-intermediates.tar.gz'
    assert not archive.exists()
    hashes = {p.name: digest(p) for p in files}
    total_bytes = sum(p.stat().st_size for p in files)
    with tarfile.open(archive, 'w:gz', compresslevel=1) as tar:
        for p in files:
            tar.add(p, arcname=p.name, recursive=False)
    with tarfile.open(archive, 'r:gz') as tar:
        assert {p.name for p in tar.getmembers()} == set(hashes)
        for name, sha in hashes.items():
            assert stream_digest(tar.extractfile(name)) == sha
    assert all(digest(p) == hashes[p.name] for p in files)
    proof = dict(status='archived_verified_unpublished_intermediates',
                 native_receipt_sha256=digest(receipt), SDK_receipt_sha256=digest(sdkpath),
                 archive_sha256=digest(archive), members=hashes, original_bytes=total_bytes,
                 archive_bytes=archive.stat().st_size,
                 all_native_products_SDK_dependencies_and_independent_audit_inputs_retained=True)
    proofpath = receipt.parent / 'unpublished-archive.json'
    assert not proofpath.exists()
    proofpath.write_text(json.dumps(proof, indent=2) + '\n')
    for p in files:
        assert p.resolve() not in protected
        assert digest(p) == hashes[p.name]
        p.unlink()
    assert digest(receipt) == proof['native_receipt_sha256']
    assert digest(sdkpath) == proof['SDK_receipt_sha256']
    record['rows'].append(dict(row_id=row['row_id'], proof=str(proofpath),
                               proof_sha256=digest(proofpath), original_bytes=total_bytes,
                               archive_bytes=archive.stat().st_size))
    save()
    if len(record['rows']) % 50 == 0:
        print('Verified SPI intermediate archives', len(record['rows']), flush=True)
assert len(record['rows']) == 540
assert all(digest(p) == sha for p, sha in pins.items())
record.update(status='passed_verified_unpublished_archive',
              total_original_bytes=sum(r['original_bytes'] for r in record['rows']),
              total_archive_bytes=sum(r['archive_bytes'] for r in record['rows']))
save()
print('Completed verified archival', len(record['rows']), flush=True)

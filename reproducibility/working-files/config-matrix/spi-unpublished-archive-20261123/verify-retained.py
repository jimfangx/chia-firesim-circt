from pathlib import Path
import hashlib,json
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text())
def D(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for block in iter(lambda:stream.read(4*1024*1024),b''):h.update(block)
 return h.hexdigest()
auditpath=base/'spi-all540-final-audit-20261122/verification.json';audit=load(auditpath);archivepath=out/'verification.json';a=load(archivepath);assert a['status']=='passed_verified_unpublished_archive' and len(a['rows'])==540;assert all(D(p)==h for p,h in a['input_sha256'].items());assert all(D(p)==h for p,h in audit['input_sha256'].items())
for row in a['rows']:
 p=Path(row['proof']);assert D(p)==row['proof_sha256'];j=load(p);assert D(p.parent/'result.json')==j['native_receipt_sha256'];assert D(base/'spi-cs-observer-20261122/sdk'/row['row_id']/'result.json')==j['SDK_receipt_sha256'];assert D(p.parent/'unpublished-intermediates.tar.gz')==j['archive_sha256']
record=dict(status='passed_all9914_independent_SPI_audit_inputs_and540_verified_archives_retained',input_sha256={str(p):D(p) for p in [Path(__file__),auditpath,archivepath]},retained_independent_audit_inputs=len(audit['input_sha256']),verified_archives=540,reclaimed_bytes=a['total_original_bytes']-a['total_archive_bytes'],scope='After verified intermediate archival, rehashed every original independently audited native/SDK/source/resource/activation input and every archive, row receipt and SDK receipt. Only uncompressed intermediate copies were removed. No new compiler/runtime/platform pass inferred.',full_matrix_complete=False);(out/'retained-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],round(record['reclaimed_bytes']/2**30,2),'GiB reclaimed',flush=True)

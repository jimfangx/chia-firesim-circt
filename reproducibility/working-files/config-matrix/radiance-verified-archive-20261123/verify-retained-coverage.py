from pathlib import Path
import hashlib,json
out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
parentpath=out.parent/'radiance-all10-qualified-audit-20261123/verification.json'
parent=load(parentpath)
assert parent['status']=='passed_independent_original_Radiance_ten_platform_baseline_coverage_with_one_source_capacity_rejection'
for p,h in parent['input_sha256'].items():assert digest(p)==h,p
batchpath=out/'batch-20261123T045131Z.json';batch=load(batchpath);assert len(batch['rows'])==8
pins={str(p):digest(p) for p in [Path(__file__),parentpath,batchpath]}
original=compressed=0
rows=[]
for row in batch['rows']:
 p=Path(row['archive_proof']);a=load(p)
 assert a['status']=='archived_verified_unpublished_intermediates'
 for k in ['native_receipt_sha256','SDK_receipt_sha256','resource_audit_sha256']:assert a[k]==row[k]
 archives=list(p.parent.glob('unpublished*.tar*'));assert len(archives)==1
 archive=archives[0];assert digest(archive)==a['archive_sha256']
 assert archive.stat().st_size==a['archive_bytes']
 pins[str(p)]=digest(p);pins[str(archive)]=a['archive_sha256']
 original+=a['original_bytes'];compressed+=a['archive_bytes']
 rows.append(dict(row_id=row['row_id'],platform=row['platform'],archive=str(archive),archive_proof=str(p),original_bytes=a['original_bytes'],archive_bytes=a['archive_bytes']))
record=dict(status='passed_retained_all10_Radiance_coverage_pins_after_eight_verified_unpublished_archives',input_sha256=pins,retained_coverage_pins=len(parent['input_sha256']),archived_rows=rows,original_bytes=original,archive_bytes=compressed,reclaimed_bytes=original-compressed,scope='Rehash all independently sealed original Radiance nine native/SDK/resources/full RTL passes and Nitefury capacity rejection evidence after archiving unpublished intermediates. Rehash archives against the existing member-by-member verification receipts. No new native cells, member extraction replay, compiler/option/runtime/FPGA or fullmatrix pass.',full_matrix_complete=False)
(out/'retained-coverage-verification.json').write_text(json.dumps(record,indent=2)+'\n')
print(record['status'],record['retained_coverage_pins'],'pins',round(record['reclaimed_bytes']/1024**3,3),'GiB reclaimed',flush=True)

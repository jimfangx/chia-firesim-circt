from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-catalog';out=w/'queued-regression';out.mkdir(exist_ok=True);binary=r/'.local/goldengate-circt-tests/goldengate-print-binding-test'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
before=sha(binary);reference=r/'.local/config-matrix/fpga-managed-print-binding/verification.json';old=json.loads(reference.read_text());assert old['passed'];cmd=[str(binary),str(out/'binding.mlir')]
with (out/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0;rows=[]
for row in old['queued_products']:
 source=Path(row['after']);candidate=out/source.name;assert sha(source)==sha(candidate)==row['sha256'],source.name
 rows.append(dict(reference=str(source),candidate=str(candidate),sha256=row['sha256']))
assert sha(binary)==before
proof=dict(passed=True,queued_byte_identical_products=len(rows),rows=rows,command=cmd,native_generator_sha256=before,prior_checkpoint_sha256=sha(reference),build_receipt_sha256=sha(w/'build-status.json'),producer_sha256=sha(__file__),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'queued-regression-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Queued CPU stream regression: all',len(rows),'generated products identical',flush=True)

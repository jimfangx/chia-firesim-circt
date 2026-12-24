from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-engine';generator=r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-engine-test';rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for label,depths,p2p in [('page-single','128',False),('page-multiple','65,128,257',False),('p2p-single','3',True),('p2p-multiple','3,5,8',True)]:
 out=w/'symbol-check-replay'/label;out.mkdir(parents=True,exist_ok=True);cmd=[str(generator),str(out),depths,str(int(p2p))]
 with (out/'run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0
 references=[w/'headers'/label]
 if (w/'rtl-pressure'/label).exists():references.append(w/'rtl-pressure'/label)
 products=[]
 for old in references:
  for name in ['native.mlir','native.const.h','allocation.json']:
   assert sha(out/name)==sha(old/name),(label,old,name)
   products.append(dict(previous=str(old/name),replay=str(out/name),sha256=sha(out/name)))
 rows.append(dict(label=label,command=cmd,products=products));print(label,len(products),'byte-identical products',flush=True)
proof=dict(passed=True,scope='External-wrapper symbol collision rejection added after runtime validation. Fresh final-generator FIRRTL, driver headers and allocations are byte-identical to every previously validated positive case; passing runtime/header evidence applies to unchanged products.',generator_sha256=sha(generator),build_receipt_sha256=sha(w/'build-status.json'),previous_source_binary_snapshot=str(w/'validated-before-symbol-check/manifest.json'),rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'symbol-check-replay-verification.json').write_text(json.dumps(proof,indent=2)+'\n')

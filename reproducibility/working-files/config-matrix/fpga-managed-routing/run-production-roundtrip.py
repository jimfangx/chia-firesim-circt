from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';old=json.loads((w/'production-run.json').read_text());cmd=old['command'].copy();cmd[-1]=str(w/'production-roundtrip');paths=cmd[1:3]
with (w/'production-roundtrip.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print((w/'production-roundtrip.log').read_text()[-2500:],flush=True);assert p.returncode==0
products=['.mlir','.json','.registration.tsv','.sources.tsv','.regions.tsv','.engine.const.h'];identical={}
for suffix in products:
 a=w/('production'+suffix);b=w/('production-roundtrip'+suffix);assert a.read_bytes()==b.read_bytes(),suffix;identical[suffix]=hashlib.sha256(b.read_bytes()).hexdigest()
proof=dict(passed=True,command=cmd,returncode=p.returncode,binary_sha256=hashlib.sha256(Path(cmd[0]).read_bytes()).hexdigest(),byte_identical_products=identical,input_sha256={x:hashlib.sha256(Path(x).read_bytes()).hexdigest() for x in paths},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'production-roundtrip-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Real production replay: all six products unchanged',flush=True)

from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-header';binary=w/'header-probe';source=r/'.local/config-matrix/fpga-managed-trace-routing/production.mlir';cmd=[str(binary),str(source),str(w/'trace-driver')];binary_sha=hashlib.sha256(binary.read_bytes()).hexdigest()
with (w/'header.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary_sha,input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
print((w/'header.log').read_text()[-3000:],flush=True);assert p.returncode==0

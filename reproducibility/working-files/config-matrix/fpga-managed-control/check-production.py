from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';cmd=[str(w/'control-probe'),str(w/'source-reference/post-fame-first-pipe-active-wrapper.mlir'),str(w/'source-reference/post-fame-control-address-decode.mlir'),str(w/'production')]
with (w/'production.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'production-run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=hashlib.sha256((w/'control-probe').read_bytes()).hexdigest(),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('production control probe',p.returncode,flush=True);print((w/'production.log').read_text()[-3000:]);assert p.returncode==0

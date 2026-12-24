from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';reference=r/'.local/config-matrix/fpga-managed-control';cmd=[str(w/'production-probe'),str(reference/'source-reference/post-fame-first-pipe-active-wrapper.mlir'),str(reference/'source-reference/post-fame-control-address-decode.mlir'),str(w/'production')]
with (w/'production.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof=dict(command=cmd,returncode=p.returncode,binary_sha256=hashlib.sha256((w/'production-probe').read_bytes()).hexdigest(),input_sha256={path:hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in cmd[1:3]},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'production-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('real production routing',p.returncode,flush=True);print((w/'production.log').read_text()[-3000:]);assert p.returncode==0

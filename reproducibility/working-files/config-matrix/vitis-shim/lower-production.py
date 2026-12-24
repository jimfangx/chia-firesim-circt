from pathlib import Path
import hashlib,json,subprocess,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';src=w/'official/production.mlir';out=w/'official/production.sv';firtool=r/'.conda-env/riscv-tools/bin/firtool';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
cmd=[str(firtool),str(src),'--format=mlir','--verilog','--preserve-aggregate=none','--disable-all-randomization','--disable-annotation-unknown','--mlir-disable-threading','-o',str(out)]
proof={'command':cmd,'compiler_sha256':sha(firtool),'input_sha256':sha(src),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(w/'lower-production-start.json').write_text(json.dumps(proof,indent=2)+'\n')
with (w/'lower-production.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof.update(returncode=p.returncode,input_preserved=sha(src)==proof['input_sha256'],compiler_preserved=sha(firtool)==proof['compiler_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
if not p.returncode:proof.update(output_sha256=sha(out),output_bytes=out.stat().st_size)
(w/'lower-production.json').write_text(json.dumps(proof,indent=2)+'\n')
print('Production Verilog lowering',p.returncode,flush=True);print((w/'lower-production.log').read_text()[-4500:],flush=True)
assert not p.returncode and proof['input_preserved'] and proof['compiler_preserved']

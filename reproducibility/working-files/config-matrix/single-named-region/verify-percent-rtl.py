from pathlib import Path
import subprocess,json,hashlib
root=Path.cwd();out=root/'.local/config-matrix/single-named-region';mlir=out/'percent-escaped.mlir';sv=out/'percent-escaped.sv'
commands=[['.local/goldengate-circt-tests/goldengate-fased-address-translation-test',str(mlir),'MainMemory_%q'],['.conda-env/riscv-tools/bin/firtool','--format=mlir',str(mlir),'-o',str(sv)],['.conda-env/bin/verilator','--lint-only','--assert','-Wno-fatal',str(sv)]]
steps=[]
for i,cmd in enumerate(commands):
 log=out/f'percent-escaped-{i}.log'
 with log.open('w') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
 steps.append({'command':cmd,'returncode':r.returncode,'log':str(log)})
 if r.returncode:raise RuntimeError(f'Stage {i} failed: {log}')
text=sv.read_text();assert 'MainMemory_%%q' in text;assert 'name = "MainMemory_%q"' in mlir.read_text()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
(out/'percent-rtl-verification.json').write_text(json.dumps({'passed':True,'steps':steps,'original_name':'MainMemory_%q','emitted_diagnostic_format':'MainMemory_%%q','mlir_sha256':sha(mlir),'sv_sha256':sha(sv)},indent=2)+'\n');print('Named-region semantic vectors, firtool lowering and Verilator assertion lint passed')

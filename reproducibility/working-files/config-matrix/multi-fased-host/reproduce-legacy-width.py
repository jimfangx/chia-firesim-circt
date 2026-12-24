from pathlib import Path
import hashlib,importlib.util,json,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-host';meta=json.loads((w/'width-test.json').read_text());test=root/'sims/firesim/sim/goldengate-circt/test/Transforms/FASEDHostWidthAdapterRTLTest.py';spec=importlib.util.spec_from_file_location('width',test);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert '100% tests passed out of 7' in (w/'initial-focused-ctest.log').read_text()
for width in [8,32,128,256,512]:
 old=root/'.local/goldengate-circt-tests/host-width-adapter-rtl'/str(width);out=w/'legacy-width-reproduction'/str(width);out.mkdir(parents=True,exist_ok=True);commands=[[meta['path'],str(width),str(out/'native.mlir')],[str(root/'.conda-env/riscv-tools/bin/firtool'),str(out/'native.mlir'),'--format=mlir','--verilog','-o',str(out/'native.sv')]]
 for i,cmd in enumerate(commands):
  with (out/f'command-{i}.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
 assert sha(out/'native.mlir')==sha(old/'native.mlir') and (out/'native.sv').read_text().replace(str(out/'native.mlir'),str(old/'native.mlir'))==(old/'native.sv').read_text()
 tb=mod.testbench((out/'native.sv').read_text(),width);assert tb==(old/'tb.sv').read_text();assert 'PASS' in (old/'run.log').read_text()
 rows.append({'width':width,'commands':commands,'byte_identical_ir_and_testbench':True,'rtl_identical_after_source_filename_relocation':True,'only_relocation':[str(out/'native.mlir'),str(old/'native.mlir')],'tested_artifacts':{str(p):sha(p) for p in [old/'native.mlir',old/'native.sv',old/'tb.sv',old/'run.log']}});print('reproduced',width,flush=True)
(w/'legacy-width-reproduction.json').write_text(json.dumps({'passed':True,'fixture_sha256':meta['sha256'],'scope':'Final constructor-explicit converter reproduces the exact IR and scoreboard, and identical RTL after relocating only the firtool input filename in source comments from the passing initial five-case, four-bit-ID converter RTL suite. No additional cycles or cases credited.','rows':rows},indent=2)+'\n')

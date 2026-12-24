from pathlib import Path
import gzip,importlib.util,re,subprocess,sys,json
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-mmio/reference-self-check';w.mkdir(exist_ok=True);tests=root/'sims/firesim/sim/goldengate-circt/test/Transforms';sys.path.insert(0,str(tests));spec=importlib.util.spec_from_file_location('mmio_test',tests/'MultiFASEDMMIORTLTest.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
source=gzip.decompress((tests/'Inputs/MultiFASEDMMIO/count2-base16.v.gz').read_bytes()).decode();modules=set(re.findall(r'^module (\w+)',source,re.M));pattern=r'\b('+'|'.join(map(re.escape,sorted(modules,key=len,reverse=True)))+r')\b';left=re.sub(pattern,r'Ref_\1',source);right=re.sub(pattern,r'Self_\1',source).replace('Self_MultiFASEDMMIOReference','MultiFASEDMMIONative');(w/'source.sv').write_text(left);(w/'self.sv').write_text(right);(w/'tb.sv').write_text(m.bench(left,right,2,16))
cmd=[str(root/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(w/'obj'),str(w/'source.sv'),str(w/'self.sv'),str(w/'tb.sv')]
with (w/'build.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
with (w/'run.log').open('w') as log:r=subprocess.run([str(w/'obj/Vtb')],stdout=log,stderr=subprocess.STDOUT)
print((w/'run.log').read_text()[-2000:]);assert r.returncode==0
(w/'verification.json').write_text(json.dumps({'passed':True,'scope':'Testbench/independent-scoreboard bringup against two copies of the original Scala oracle. This is not native compiler validation and contributes zero native-comparison cycles.','native_comparison_cycles':0},indent=2)+'\n')

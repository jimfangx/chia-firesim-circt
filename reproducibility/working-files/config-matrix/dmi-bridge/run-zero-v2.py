import hashlib,json,subprocess,shutil
from pathlib import Path
r=Path('/scratch/jfx/fsim-circt');p=r/'.local/config-matrix/dmi-bridge';out=p/'zero-v2';out.mkdir(exist_ok=True)
def sha(x):return hashlib.sha256(Path(x).read_bytes()).hexdigest()
image=json.loads((p/'component-v2/image.json').read_text());tool=r/'.conda-env/riscv-tools/bin/firtool';matches=[]
old=json.loads((p/'rtl/verification.json').read_text());assert old['passed']
for case in old['runs']:
 d=out/'identity'/case['case'];d.mkdir(parents=True,exist_ok=True);ctrl=next(x for x in json.loads((p/'reference/runs.json').read_text())['cases'] if x['name']==case['case'])['control_address_bits'];ir=d/'native.mlir';sv=d/'native.sv'
 subprocess.run([image['path'],str(ir),','.join(map(str,case['widths'])),str(ctrl)],check=True)
 subprocess.run([str(tool),str(ir),'--format=mlir','--disable-all-randomization','--strip-debug-info','-o',str(sv)],check=True)
 match={name:sha(d/name)==sha(p/'rtl'/case['case']/name) for name in ['native.mlir','native.sv']};assert all(match.values()),(case['case'],match);matches.append({'case':case['case'],'identical':match,'sha256':{str(d/name):sha(d/name) for name in match}})
(p/'component-v2/prior-geometry-identity.json').write_text(json.dumps({'passed':True,'image':image,'cases':matches,'preserved_comparison_cycles':old['comparison_cycles'],'additional_cycles_credited':0},indent=2)+'\n')
cmd=['python3',str(r/'sims/firesim/sim/goldengate-circt/test/Transforms/DMIBridgeRTLTest.py'),'--native-test',image['path'],'--firtool',str(tool),'--verilator',str(r/'.conda-env/bin/verilator'),'--reference-dir',str(p/'reference-zero'),'--output-dir',str(out/'rtl')];(out/'command.json').write_text(json.dumps(cmd,indent=2)+'\n');subprocess.run(cmd,check=True)
cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(r/'.local/goldengate-circt-tests'),'--no-tests=error','-R','^goldengate-dmi-bridge$','--output-on-failure','-j','1']
with (out/'ctest.log').open('w') as f:result=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
shutil.copyfile(r/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log',out/'LastTest.log');(out/'ctest.json').write_text(json.dumps({'command':cmd,'returncode':result.returncode,'image':image},indent=2)+'\n');assert result.returncode==0;print('Zero-width comparison and CTest passed; previous six native IR/SV exports byte-identical.',flush=True)

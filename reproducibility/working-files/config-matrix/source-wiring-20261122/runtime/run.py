from pathlib import Path
import json,subprocess,hashlib,os
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):D(p) for p in [Path(__file__),out/'test.cpp',out/'wired.mlir',root/'.local/goldengate-circt-tests/goldengate-source-sink-wiring-test',out.parent/'compiler.json',out.parent/'ctest-wiring-result.json']}
assert json.loads((out.parent/'ctest-wiring-result.json').read_text())['returncode']==0
text=(out/'wired.mlir').read_text();needle='rawAnnotations = [{class = "test.Unknown", pin = "opaque", target = "~Foreign|Missing>literal"}]';assert text.count(needle)==1
(out/'wired-runtime.mlir').write_text(text.replace(needle,'rawAnnotations = []'))
record={'status':'running','input_sha256':pins,'steps':[],'runtime_export_metadata_only_change':'Remove only preserved test.Unknown annotation with deliberately foreign literal target. Unit proof separately verifies it is preserved; firtool emitter resolves unknown annotation targets before discarding them. No FIRRTL operation, port, type, constant or connection is changed.','scope':'Actual native source/sink router -> complete ground normalization -> RTL -> two shared Sink instances, sibling source and independent top enable, 774-bit payload and declaration/port namespace collision. No whole FPGA execution.','full_matrix_complete':False}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
def run(name,cmd):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(name,r.returncode,flush=True);assert r.returncode==0
run('rtl',[str(root/'.conda-env/riscv-tools/bin/firtool'),str(out/'wired-runtime.mlir'),'--format=mlir','-o',str(out/'wired.sv')])
run('build',[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','Top','--Mdir',str(out/'obj'),'-CFLAGS','-std=c++17 -O2',str(out/'wired.sv'),str(out/'test.cpp')])
run('run',[str(out/'obj/VTop')]);record['coverage']=json.loads((out/'run.log').read_text());record['status']='passed';(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')

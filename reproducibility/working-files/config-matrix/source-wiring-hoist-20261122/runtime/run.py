from pathlib import Path
import json,subprocess,hashlib,os
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
pins={str(p):D(p) for p in [Path(__file__),out/'test.cpp',root/'.local/goldengate-circt-tests/goldengate-source-sink-wiring-test',out.parent/'compiler.json',out.parent/'test-emitter-build-result.json']}
record={'status':'running','input_sha256':pins,'cases':[],'scope':'Actual native source/sink plus declaration/default hoisting, structured-field fallback and normalization -> RTL. Shared sinks, namespace collision, scalar and field sources, conditional instance with no inputs, conditional instance with guarded inputs and explicit unspecified defaults. No conditional input predicate is removed.','full_matrix_complete':False}
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
for name,suffix,flags in [('fanout','',[]),('field','.field.mlir',[]),('nested-constant','.nested-constant.mlir',['+constant']),('nested-input','.nested-input.mlir',[])]:
 source=out/('wired.mlir'+suffix);pins[str(source)]=D(source);directory=out/name;directory.mkdir(exist_ok=False);text=source.read_text();sentinel='rawAnnotations = [{class = "test.Unknown", pin = "opaque", target = "~Foreign|Missing>literal"}]'
 if sentinel in text:text=text.replace(sentinel,'rawAnnotations = []')
 (directory/'input.mlir').write_text(text);entry={'name':name,'steps':[]};record['cases'].append(entry);save()
 cmds=[('rtl',[str(root/'.conda-env/riscv-tools/bin/firtool'),str(directory/'input.mlir'),'--format=mlir','-o',str(directory/'design.sv')]),('build',[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','Top','--Mdir',str(directory/'obj'),'-CFLAGS','-std=c++17 -O2',str(directory/'design.sv'),str(out/'test.cpp')]),('run',[str(directory/'obj/VTop')]+flags)]
 for stage,cmd in cmds:
  with (directory/(stage+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  entry['steps'].append({'name':stage,'command':cmd,'returncode':r.returncode,'log_sha256':D(directory/(stage+'.log'))});save();assert r.returncode==0,(name,stage)
 entry['coverage']=json.loads((directory/'run.log').read_text());save();print('Native source wiring RTL case',name,entry['coverage'],flush=True)
record.update(status='passed',all_invocations_finished=True);save()

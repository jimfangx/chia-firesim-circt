from pathlib import Path
import json,subprocess,hashlib,shlex
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests';src=root/'sims/firesim/sim/goldengate-circt'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
compiler=load(root/'.local/config-matrix/source-wiring-hoist-20261122/compiler.json');assert D(compiler['path'])==compiler['sha256'];proof=load(root/'.local/config-matrix/source-wiring-hoist-20261122/verification.json');assert proof['status']=='passed_archived_source_and_regressions'
pins={str(p):D(p) for p in [Path(__file__),out/'fixture.json',out/'core.fir',out/'core.anno.json',out/'key.json',src/'test/Support/PeekPokeMultiPortBankProbe.cpp',src/'test/Support/PeekPokeMultiPortProbe.cpp']};record={'status':'running','steps':[],'input_sha256':pins,'compiler':compiler,'full_matrix_complete':False}
def run(name,cmd,cwd=root):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=cwd,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});save();assert r.returncode==0,(name,(out/(name+'.log')).read_text()[-3000:]);print(name,'passed',flush=True)
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'native-build.json').write_text(json.dumps(record,indent=2)+'\n')
run('lower-types',[compiler['path'],str(out/'core.fir'),'--annotation-file',str(out/'core.anno.json'),'--output-dir',str(out/'lowered'),'--lower-types'])
run('export-fir',[str(root/'.conda-env/riscv-tools/bin/circt-translate'),'--export-firrtl',str(out/'lowered/post-lower-types.mlir'),'-o',str(out/'lowered/core.fir')])
run('core',[compiler['path'],str(out/'lowered/core.fir'),'--annotation-file',str(out/'lowered/post-lower-types-all.json'),'--output-dir',str(out/'native'),'--rewrite-fame-model-graph-boundary'])
old=load(root/'.local/config-matrix/spi-peekpoke-transport-20261122/widget-build.json');compile=old['compile_command'].copy();oldobj=compile[compile.index('-o')+1];obj=str(out/'emitter.o');exe=str(out/'emit-widget')
compile=[obj if x==oldobj else str(out/'emitter.d') if x.endswith('/emitter.d') else x for x in compile]
run('emitter-compile',compile,build)
commands=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=build,text=True).splitlines();line=next(c for c in commands if ' -o goldengate-circt ' in c);tokens=shlex.split(line);link=tokens[tokens.index('/usr/bin/c++'):]
if '&&' in link:link=link[:link.index('&&')]
link=[obj if x.endswith('/tools/goldengate.cpp.o') else x for x in link if not x.startswith('-Wl,--dependency-file=')];link[link.index('-o')+1]=exe
for a in link:
 p=Path(a) if Path(a).is_absolute() else build/a
 if a.endswith(('.o','.a','.so')) and str(p)!=obj and p.is_file():pins[str(p.resolve())]=D(p)
run('emitter-link',link,build);run('widget-mlir',[exe,str(out/'key.json'),str(out/'widget.mlir')]);run('widget-sv',[str(root/'.conda-env/riscv-tools/bin/firtool'),'--format=mlir',str(out/'widget.mlir'),'-o',str(out/'widget.sv')]);record['status']='passed';record['products']={str(p):D(p) for p in [out/'widget.sv',out/'native/post-fame-model-graph-boundary.sv']};save()

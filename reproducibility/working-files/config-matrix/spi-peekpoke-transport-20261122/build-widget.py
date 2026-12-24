from pathlib import Path
import hashlib,json,subprocess,shlex
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
current=root/'.local/config-matrix/hls-external-dependencies-v2-20261122';assert load(current/'verification.json')['status']=='passed';br=load(current/'build-result.json');src=root/'sims/firesim/sim/goldengate-circt';assert all(D(src/n)==h for n,h in br['source_sha256'].items())
previous=load(root/'.local/config-matrix/peekpoke-multi-mmio/probe-build.json');compile=previous['compile'].copy();source=src/'test/Support/PeekPokeMultiPortBankProbe.cpp';obj=out/'emitter.o';exe=out/'emit-widget'
compile[compile.index('-c')+1]=str(source);compile[compile.index('-o')+1]=str(obj)
for flag in ['-MT','-MF']:
 if flag in compile:compile[compile.index(flag)+1]=str(obj) if flag=='-MT' else str(out/'emitter.d')
commands=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=build,text=True).splitlines()
line=next(c for c in commands if ' -o goldengate-circt ' in c);tokens=shlex.split(line);link=tokens[tokens.index('/usr/bin/c++'):]
if '&&' in link:link=link[:link.index('&&')]
link=[str(obj) if x.endswith('/tools/goldengate.cpp.o') else x for x in link if not x.startswith('-Wl,--dependency-file=')];link[link.index('-o')+1]=str(exe)
pins={str(p):D(p) for p in [Path(__file__),source,out/'key.json',current/'build-result.json']}
for arg in link:
 p=Path(arg) if Path(arg).is_absolute() else build/arg
 if arg.endswith(('.o','.a','.so')) and p!=obj and p.is_file():pins[str(p.resolve())]=D(p)
for label,cmd in [('compile',compile),('link',link)]:
 with (out/(label+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=build,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,(label,(out/(label+'.log')).read_text()[-3000:])
commands=[[str(exe),str(out/'key.json'),str(out/'widget.mlir')],[str(root/'.conda-env/riscv-tools/bin/firtool'),'--format=mlir',str(out/'widget.mlir'),'-o',str(out/'widget.sv')]]
for i,cmd in enumerate(commands):
 with (out/(str(i)+'-emit.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,(out/(str(i)+'-emit.log')).read_text()[-3000:]
assert all(D(p)==h for p,h in pins.items())
result={'status':'passed','compile_command':compile,'link_command':link,'emit_commands':commands,'emitter_sha256':D(exe),'native_widget_mlir_sha256':D(out/'widget.mlir'),'native_widget_sv_sha256':D(out/'widget.sv'),'input_sha256':pins,'scope':'Canonical CURRENT native complete PeekPoke widget including its STEP queue, MCR bank and AXI interface, built for reset1/response4/request11. Link objects belong to fully built6687compiler epoch; all source manifests match before/after. Timing protocol validation pending; no whole SPI target claim.','full_matrix_complete':False}
(out/'widget-build.json').write_text(json.dumps(result,indent=2)+'\n');print('Current complete native PeekPoke SPI-layout widget emitted',flush=True)

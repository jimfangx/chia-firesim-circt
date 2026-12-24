from pathlib import Path
import hashlib,json,shlex,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests';src=root/'sims/firesim/sim/goldengate-circt'
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
assert load(out/'build-result.json')['returncode']==0
compiler=load(out/'compiler.json');assert D(compiler['path'])==compiler['sha256']
source=src/'test/Support/FPGAManagedCospikeProbe.cpp';obj=out/'FPGAManagedCospikeProbe.o';binary=out/'fpga-managed-cospike-probe'
compile=['/usr/bin/c++','-O3','-DNDEBUG','-std=c++17','-fno-rtti','-I'+str(src/'include'),'-I'+str(root/'.conda-env/riscv-tools/include'),'-isystem',str(root/'.conda-env/include'),'-c',str(source),'-o',str(obj)]
with (out/'probe-compile.log').open('w') as log:r=subprocess.run(compile,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0, 'probe compile failed'
command=subprocess.run(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-C',str(build),'-t','commands','goldengate-circt'],cwd=root,capture_output=True,text=True);assert command.returncode==0
line=next(l for l in reversed(command.stdout.splitlines()) if ' -o goldengate-circt ' in l);tokens=shlex.split(line);begin=tokens.index('/usr/bin/c++');tokens=tokens[begin:];tokens=tokens[:tokens.index('&&')] if '&&' in tokens else tokens
main='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';assert tokens.count(main)==1;tokens[tokens.index(main)]=str(obj);tokens[tokens.index('-o')+1]=str(binary)
pins={str(p):D(p) for p in [Path(__file__),source,src/'lib/Support/CospikeValidation.cpp',src/'lib/Support/FPGAManagedCospikeHeader.cpp',out/'compiler.json',Path(compiler['source_build_receipt']),obj]}
objects={str((build/p).resolve()):D(build/p) for p in tokens if p.endswith('.o') and p!=str(obj)}
with (out/'probe-link.log').open('w') as log:r=subprocess.run(tokens,cwd=build,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0, 'probe link failed'
fixture=root/'.local/config-matrix/cospike-count-integration-20261123/ECC-debug/candidate/post-fame-first-pipe-active-wrapper.mlir';proof=out/'probe-result.json';cmd=[str(binary),str(fixture),str(proof)]
with (out/'probe.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record=dict(status='probe_terminal_requires_audit',returncode=r.returncode,compile_command=compile,link_command=tokens,command=cmd,input_sha256=pins,production_objects_sha256=objects,full_matrix_complete=False)
(out/'probe-terminal.json').write_text(json.dumps(record,indent=2)+'\n');assert r.returncode==0, 'probe execution failed'
result=load(proof);assert result['passed'] and result['positive_complete_Vitis_components']==2 and result['atomic_negative_cases']==20
pins.update({str(p):D(p) for p in [binary,fixture,proof,out/'probe-compile.log',out/'probe-link.log',out/'probe.log']})
for case in [1,2]:
 directory=out/('SDK-component'+str(case));directory.mkdir(exist_ok=True);header=directory/'FireSim-generated.const.h';header.write_bytes(Path(str(proof)+'.case'+str(case)+'.const.h').read_bytes());sdk=directory/'sdk.cpp';sdk.write_bytes((root/'automation/config_matrix/reference/SDKHeaderProbe.cc').read_bytes());dep=directory/'sdk.d'
 cmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','probe','-I'+str(directory),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(sdk)]
 with (directory/'sdk.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0, 'component actual SDK compile failed'
 dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);pins.update({str(Path(p).resolve()):D(p) for p in dependencies});pins[str(directory/'sdk.log')]=D(directory/'sdk.log')
assert all(D(p)==h for p,h in objects.items()) and all(D(p)==h for p,h in pins.items())
record.update(status='passed_original_shaped_FPGA_Cospike_Print_components_and_atomic_rejections_and_real_SDK',input_sha256=pins,actual_SDK_compilations=2,source=dict(real_Print_Cospike_order=True,Cospike_Print_Cospike_order=True),scope='Two component fixtures extend actual unchanged ECC post-FAME unit hardware with source-shaped constant Cospike trace channels, retaining original module bodies through complete Vitis host composition. Original Cospike packet/ABI code reused, source order/depth/live route validated, zero software registers with exact source two-byte Cospike control endpoints, complete driver registry and20 atomic fault rejections; both complete headers compile against real SDK. Linked actual frozen compiler objects replacing only Main. Not original Chipyard target matrix cells, source-data runtime cosimulation, FPGA or wholematrix proof.')
(out/'probe-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)

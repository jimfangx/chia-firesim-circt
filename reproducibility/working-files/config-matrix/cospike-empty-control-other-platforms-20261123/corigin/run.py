from pathlib import Path
import hashlib,json,shlex,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;platform=out.name
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/tools'));import publication_resources,verify_resource_headers
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
compilerpath=Path(sys.argv[1]);compiler=load(compilerpath);assert digest(compiler['path'])==compiler['sha256']
(out/'compiler.json').write_text(json.dumps(compiler,indent=2)+'\n')
parentpath=base/'cospike-current-reproduction-20261123/verification.json';parent=load(parentpath)
assert parent['returncode']==1 and parent['target']=='firechip.chip.FireSimLargeBoomCospikeConfig'
source=Path(parent['command'][1]).parent;candidate=out/'candidate';assert not candidate.exists()
pins={str(p):digest(p) for p in [Path(__file__),out/'compiler.json',Path(compiler['path']),parentpath,Path(compiler['source_build_receipt']),root/'automation/config_matrix/reference/SDKHeaderProbe.cc']}
for n in ['FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json']:
 f=source/n;assert digest(f)==parent['input_sha256'][str(f)];pins[str(f)]=digest(f)
annotations=load(source/'FireSim.anno.json');original=[a for a in annotations if a.get('widgetClass')=='firechip.goldengateimplementations.CospikeBridgeModule'];assert len(original)==1
cmd=[compiler['path'],str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(candidate),'--compile-baseline','--platform-config',matrix.PLATFORMS[platform],'--nic-mode=normal','--output-filename-base','FireSim-generated']
record=dict(status='native_running',compiler=compiler,target=parent['target'],platform=platform,input_sha256=pins,command=cmd,original_widths=original[0]['widgetConstructorKey']['widths'],original_channels=len(original[0]['bridgeChannels']),scope='Exact complete original BOOM Cospike target/input retained from diagnosed baseline, source-correct Cospike production support with original two-byte empty control endpoints and CPU/raw FPGA stream paths. Actual native products/SDK constructor dependency compile/resources/full synthesis FPGATop checks required for pass. Historical input epoch is explicit; separate fresh99140 whole-input fidelity proof preserves all original hardware and annotations with only17 diagnostic relocations. This row claims only its actual platform and requires SDK/resources/fullRTL. No runtime/FPGA/options/full matrix claim.',full_matrix_complete=False)
p=out/'verification.json';assert not p.exists()
def save():
 assert all(digest(p)==h for p,h in pins.items());p.write_text(json.dumps(record,indent=2)+'\n')
def run(command,name):
 start=time.monotonic()
 with (out/name).open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 return r.returncode,round(time.monotonic()-start,3)
save()
try:
 rc,seconds=run(cmd,'native.log');record.update(native_returncode=rc,native_seconds=seconds);save()
 if rc:
  record.update(status='failed_native_original_Cospike_production',error_lines=[l for l in (out/'native.log').read_text().splitlines() if 'goldengate-circt:' in l or 'error:' in l][-15:]);save();print(record['status'],record['error_lines'],flush=True);raise SystemExit(rc)
 products,error=matrix.complete_files(candidate,platform);assert not error,error
 record.update(status='native_passed_consumers_pending',products=products);pins.update({str(candidate/n):h for n,h in products.items()});save()
 result=verify_resource_headers.audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate)
 (out/'resource-verification.json').write_text(json.dumps(result,indent=2)+'\n');assert result['status']=='passed',result['errors']
 sdk=out/'sdk.cpp';sdk.write_bytes((root/'automation/config_matrix/reference/SDKHeaderProbe.cc').read_bytes());dep=out/'sdk.d'
 sdkcmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','probe','-I'+str(candidate),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(sdk)]
 rc,seconds=run(sdkcmd,'sdk.log');record.update(SDK_returncode=rc,SDK_seconds=seconds,SDK_command=sdkcmd);save();assert rc==0
 dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);pins.update({str(Path(p).resolve()):digest(p) for p in dependencies})
 payload=out/'payload';staged=publication_resources.stage(source/'FireSim.fir',source/'FireSim.anno.json',candidate,payload)
 pins.update({str(payload/n):h for n,h in staged['outputs'].items()})
 primitive=root/'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v';pins[str(primitive)]=digest(primitive)
 lint=[str(root/'.conda-env/bin/verilator'),'--lint-only','--timing','--top-module','FPGATop','-Wno-fatal','-DSYNTHESIS','-I'+str(payload),'-I'+str(candidate),str(payload/'FireSim-generated.sv'),str(primitive)]
 record.update(status='full_RTL_consumer_running',RTL_command=lint);save();rc,seconds=run(lint,'full-RTL.log');record.update(RTL_returncode=rc,RTL_seconds=seconds);save();assert rc==0
 final=load(candidate/'post-bridge-extraction-all.json');bridges=[a for a in final if a.get('widgetClass')=='firechip.goldengateimplementations.CospikeBridgeModule'];assert len(bridges)==1 and bridges[0]['widgetConstructorKey']==original[0]['widgetConstructorKey']
 for n in ['native.log','sdk.log','full-RTL.log','resource-verification.json']:pins[str(out/n)]=digest(out/n)
 record.update(status='passed_original_BOOM_Cospike_platform_native_SDK_resources_and_full_RTL',SDK_dependencies=len(dependencies),resource_status=result['status']);save();print(record['status'],flush=True)
except Exception as e:
 record.update(status='failed_original_Cospike_production_audit',exception=repr(e));save();raise

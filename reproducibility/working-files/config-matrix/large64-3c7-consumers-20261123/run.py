from pathlib import Path
import hashlib,json,subprocess,shlex,sys,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/tools'));import publication_resources,verify_resource_headers
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
parentpath=base/'fame-completion-batch-20261123/large64/verification.json';parent=load(parentpath);case=next(c for c in parent['cases'] if c['name']=='f2');assert case['native_returncode']==0
command=case['command'];source=Path(command[1]).parent;candidate=Path(command[command.index('--output-dir')+1]);compilerpath=base/'fame-completion-batch-20261123/compiler.json';compiler=load(compilerpath);assert D(compiler['path'])==compiler['sha256']
pins={str(p):D(p) for p in [Path(__file__),parentpath,compilerpath,Path(compiler['path']),source/'FireSim.fir',source/'FireSim.anno.json',root/'automation/config_matrix/reference/SDKHeaderProbe.cc',base/'fame-completion-batch-20261123/large64-launcher.log',base/'large64-3c7-product-diagnosis-20261123/module-differences.json']}
for n,h in case['products'].items():assert D(candidate/n)==h;pins[str(candidate/n)]=h
annotations=load(source/'FireSim.anno.json');traces=[a for a in annotations if a.get('widgetClass')=='firechip.goldengateimplementations.TracerVBridgeModule'];assert len(traces)==64 and all(a['widgetConstructorKey']['retireWidth']==4 for a in traces)
record=dict(status='checking_existing_native_F2_products',compiler=compiler,native_returncode=0,native_seconds=case['native_seconds'],original_harness_returncode=1,original_harness_failure='published product byte identity rejected RTL and bound memory-origins hash against older a9 epoch',semantic_product_comparison='pending',input_sha256=pins,scope='Consumer continuation for actual terminal3c7native0/resource0 original64coreMegaBOOMV4F2 products. Original harness byte rejection retained unchanged. No native rerun, target shrinking, accepted product equivalence, Vitis/FPGA/runtime/fullmatrix claim. This receipt can establish only actual SDK/resource/generatedRTL consumption; RTL differences remain independently unqualified.',full_matrix_complete=False)
p=out/'verification.json';assert not p.exists()
def save():
 assert all(D(n)==h for n,h in pins.items());p.write_text(json.dumps(record,indent=2)+'\n')
def run(command,name):
 start=time.monotonic()
 with (out/name).open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 return r.returncode,round(time.monotonic()-start,3)
save()
try:
 resource=verify_resource_headers.audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);(out/'resource-verification.json').write_text(json.dumps(resource,indent=2)+'\n');assert resource['status']=='passed'
 pins[str(out/'resource-verification.json')]=D(out/'resource-verification.json');sdk=out/'sdk.cpp';sdk.write_bytes((root/'automation/config_matrix/reference/SDKHeaderProbe.cc').read_bytes());dep=out/'sdk.d'
 command=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','probe','-I'+str(candidate),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(sdk)]
 rc,seconds=run(command,'sdk.log');record.update(SDK_returncode=rc,SDK_seconds=seconds,SDK_command=command);save();assert rc==0
 dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);pins.update({str(Path(n).resolve()):D(n) for n in dependencies});record['SDK_dependencies']=len(dependencies)
 payload=out/'payload';staged=publication_resources.stage(source/'FireSim.fir',source/'FireSim.anno.json',candidate,payload);pins.update({str(payload/n):h for n,h in staged['outputs'].items()})
 primitive=root/'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v';pins[str(primitive)]=D(primitive)
 command=[str(root/'.conda-env/bin/verilator'),'--lint-only','--timing','--top-module','FPGATop','-Wno-fatal','-DSYNTHESIS','-I'+str(payload),'-I'+str(candidate),str(payload/'FireSim-generated.sv'),str(primitive)]
 record.update(status='SDK_resources_passed_full_RTL_consumer_running_product_equivalence_pending',RTL_command=command);save();rc,seconds=run(command,'full-RTL.log');record.update(RTL_returncode=rc,RTL_seconds=seconds);save();assert rc==0
 for n in ['sdk.log','full-RTL.log']:pins[str(out/n)]=D(out/n)
 record['status']='passed_existing_original64core_F2_SDK_resources_full_RTL_consumers_product_equivalence_pending';save();print(record['status'],flush=True)
except Exception as error:
 record.update(status='failed_existing_original64core_F2_consumer',exception=repr(error));save();raise

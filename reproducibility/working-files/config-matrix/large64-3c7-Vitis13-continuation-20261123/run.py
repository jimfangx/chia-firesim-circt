from pathlib import Path
import hashlib,json,shlex,subprocess,sys,time,collections
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;platform='vitis'
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/tools'));import publication_resources,verify_resource_headers
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
archive=base/'large64-3c7-verified-native-archive-20261123/verification.json'
while not archive.exists() or not load(archive)['status'].startswith('passed_verified3c7_'):time.sleep(10)
compilerpath=base/'fame-completion-batch-20261123/compiler.json';compiler=load(compilerpath);assert digest(compiler['path'])==compiler['sha256']
(out/'compiler.json').write_text(json.dumps(compiler,indent=2)+'\n')
originaldir=base/'cloned-v4-source-20261122';fidelitypath=originaldir/'target-fidelity.json';fidelity=load(fidelitypath);assert fidelity['status']=='passed' and fidelity['identical_reachable_definitions']==2351
parentpath=originaldir/'elaboration-results.json';parent=load(parentpath);assert parent['all_invocations_finished'];source=originaldir/'firesim'
elaboration=next(e for e in parent['elaborations'] if e['name']=='firesim');assert all(digest(source/n)==h for n,h in elaboration['products'].items())
annotations=load(source/'FireSim.anno.json');traces=[a for a in annotations if 'TracerV' in a.get('widgetClass','')];assert len(traces)==64 and all(a['widgetConstructorKey']['retireWidth']==4 for a in traces)
constructors=lambda rows:collections.Counter(json.dumps((r['widgetClass'],r.get('widgetConstructorKey')),sort_keys=True) for r in rows if 'widgetClass' in r)
candidate=out/'candidate';assert not candidate.exists()
pins={str(p):digest(p) for p in [Path(__file__),out/'compiler.json',Path(compiler['path']),Path(compiler['source_build_receipt']),fidelitypath,parentpath,archive,root/'automation/config_matrix/reference/SDKHeaderProbe.cc']}
for n,h in elaboration['products'].items():pins[str(source/n)]=h
cmd=[compiler['path'],str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(candidate),'--compile-baseline','--platform-config','BaseVitisConfig','--nic-mode=normal','--output-filename-base','FireSim-generated','--control-address-bits=13']
record=dict(status='native_running',compiler=compiler,target='original64core_MegaBOOMV4',platform=platform,control_address_bits=13,input_sha256=pins,command=cmd,core_count=64,tracer_count=64,retire_width=4,scope='Explicit Vitis13 continuation for the unchanged2351definition/64core/64TracerVretire4 original target and frozen3c7compiler. Prior combined harness is actually terminal1 after successful F2native0/resources0 because two older-epoch published products differ; that failure remains untouched and independent F2semantic qualification is pending. Vitis had not launched in that terminal harness. This new row runs the originally planned separate Vitis13 cell, requiring SDK/resources/fullRTL on actual native success. No defaultVitis12, full F2 equivalence, source reduction, runtime, FPGA or wholematrix claim.',full_matrix_complete=False)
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
  record.update(status='failed_native_original64core_Vitis13',error_lines=[l for l in (out/'native.log').read_text().splitlines() if 'goldengate-circt:' in l or 'error:' in l][-15:]);save();print(record['status'],record['error_lines'],flush=True);raise SystemExit(rc)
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
 final=load(candidate/'post-bridge-extraction-all.json');assert not (constructors(annotations)-constructors(final))
 for n in ['native.log','sdk.log','full-RTL.log','resource-verification.json']:pins[str(out/n)]=digest(out/n)
 record.update(status='passed_original64core_MegaBOOMV4_Vitis13_native_SDK_resources_full_RTL',SDK_dependencies=len(dependencies),resource_status=result['status']);save();print(record['status'],flush=True)
except Exception as e:
 record.update(status='failed_original64core_Vitis13_production_audit',exception=repr(e));save();raise

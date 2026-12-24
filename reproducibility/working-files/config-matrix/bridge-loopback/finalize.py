import json,hashlib,shutil
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
ROOT=Path('/scratch/jfx/fsim-circt'); OUT=ROOT/'.local/config-matrix/bridge-loopback'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def read(n):return json.loads((OUT/n).read_text())
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def check(mapping,base=None):
 for f,h in mapping.items():
  p=Path(f) if base is None else base/f
  assert sha(p)==h,str(p)
images=read('component/images.json')
for image in images.values():assert sha(image['path'])==image['sha256']
build=read('component/build.json');ctest=read('portable-ctest.json')
assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved']
assert ctest['returncode']==0 and ctest['sources_unchanged'] and ctest['protected_preserved']
check(build['protected_sha256']);check(ctest['protected_sha256']);check(ctest['source_sha256'])
changed=[f for f,h in build['source_sha256'].items() if sha(f)!=h]
assert changed==[str(ROOT/'sims/firesim/sim/goldengate-circt/CMakeLists.txt')],changed
assert (OUT/'portable-LastTest.log').read_text().count('Test Passed.')==3
rtl=read('rtl-final/verification.json');assert rtl['passed'] and len(rtl['cases'])==6
for case in rtl['cases']:check(case['artifacts'])
for f,h in rtl['input_sha256'].items():
 if sha(f)!=h:assert sha(OUT/'rtl-final/source-snapshot'/Path(f).name)==h
assert sum(c['vectors'] for c in rtl['cases'])==98304
assert sum(c['comparison_samples'] for c in rtl['cases'])==344064
peq=read('portable-equivalence.json');assert peq['passed'] and peq['additional_unique_vectors_credited']==0
assert all(c['native_ir_identical'] and all(c['artifacts_identical'].values()) for c in peq['cases'])
smoke=read('platform-smoke.json');sdk=read('platform-sdk-verification.json')
assert smoke['all_invocations_finished'] and len(smoke['cases'])==smoke['planned_cases']==10
assert sdk['passed'] and len(sdk['cases'])==10 and sdk['platform_smoke_receipt_sha256']==sha(OUT/'platform-smoke.json')
check(smoke['input_sha256']);assert sha(smoke['source_receipt'])==smoke['source_receipt_sha256']
for c in smoke['cases']:
 assert c['returncode']==0 and c['loopbacks_channelized']==1
 cmd=c['command'];base=Path(cmd[cmd.index('--output-dir')+1]);check(c['products'],base)
for c in sdk['cases']:
 assert c['source_constructors_retained'] and c['memory_origins_bound_to_sv']
 check(c['sdk_input_sha256'])
bounded=read('bounded-control-full-address/verification.json');assert bounded['passed'] and bounded['returncode']==0
cmd=bounded['commands'][-1];check(bounded['products'],Path(cmd[cmd.index('--output-dir')+1]))
reg=read('regression/regressions.json');assert reg['passed'] and len(reg['cases'])==3
kinds=Counter()
for c in reg['cases']:
 cmd=c['command'];check(c['products'],Path(cmd[cmd.index('--output-dir')+1]));kinds.update(c['classifications'].values())
assert kinds=={'identical':38,'output_path_only':2},kinds
library=read('library-replays.json');assert len(library['cases'])==2
assert all(c['bridge_loopback_stage_passed'] and c['returncode']!=0 for c in library['cases'])
assert 'DMIBridgeModule' in library['cases'][1]['log_tail']
before=read('small-bounded-before.json');assert before['expected_failure_reproduced'] and before['same_frontend_inputs_as_passing_control']
receipts=['component/build.json','component/images.json','portable-ctest.json','portable-LastTest.log','portable-equivalence.json','rtl-final/verification.json','regression/regressions.json','platform-smoke.json','platform-sdk-verification.json','library-replays.json','small-bounded-before.json','direct-reset-replay.json','bounded-control-full-address/verification.json','small-bounded-control/verification.json','reference/original/compile.json','reference/original/runs.json']
sources={Path(f) for f in ctest['source_sha256']}
sources.update((ROOT/'automation/config_matrix/reference').glob('*Bridge*ResetHarness.scala'))
sources.add(ROOT/'automation/config_matrix/reference/BridgeLoopbackReference.scala')
sources.update((ROOT/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/FAMEBridgeLoopback').rglob('*'))
for c in sdk['cases']:sources.update(Path(f) for f in c['sdk_input_sha256'])
manifest={}
for p in sorted(sources):
 if not p.is_file():continue
 h=sha(p)
 try:relative=p.relative_to(ROOT)
 except ValueError:relative=Path('external')/h/p.name
 dest=OUT/'source-snapshot'/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
 assert sha(dest)==h;manifest[str(p)]={'sha256':h,'snapshot':str(dest)}
write(OUT/'source-snapshot/manifest.json',manifest)
verification={'passed':True,'full_matrix_complete':False,'compiler':images['goldengate-circt'],'component_images':images,'verified_utc':datetime.now(timezone.utc).isoformat(),'source_snapshot':str(OUT/'source-snapshot/manifest.json'),'source_snapshot_sha256':sha(OUT/'source-snapshot/manifest.json'),'source_files_frozen':len(manifest),'build_source_delta':'Only test registration changed in CMakeLists.txt after successful build; all C++ and headers unchanged. Portable CTests ran with this registration.','portable_ctests':3,'original_transform_rtl_shapes':6,'unique_rtl_vectors':98304,'comparison_samples':344064,'portable_additional_unique_vectors':0,'synthetic_compile_cases':11,'synthetic_compile_scope':'Ten 256-MiB AXI-read controls on ten platforms, plus one separate 32-bit address-domain control on F2. No real library-target coverage is claimed.','legacy_regression_cases':3,'legacy_product_classifications':dict(kinds),'sdk_header_typechecks':10,'actual_library_target':{'name':'freechips.rocketchip.system.DefaultConfig','platforms':['f2','vitis'],'reset_stage_passed':True,'whole_compile_passed':False,'remaining_gap':'Native DMI bridge scheduling, queues, MMIO, top-level binding and driver header support.'},'additional_gap':'Original FASED CompleteConfig(edge=None) address/allocation/geometry defaults; original-source 32-case reference exists, native feature remains pending.','receipts':{n:sha(OUT/n) for n in receipts}}
write(OUT/'verification.json',verification)
status_path=ROOT/'.local/config-matrix/status.json';status=json.loads(status_path.read_text())
if status['working_compiler']['sha256']!=images['goldengate-circt']['sha256']:status['previous_working_compiler_before_bridge_loopback']=status['working_compiler']
status['working_compiler']={**images['goldengate-circt'],'scope':'Native direct bridge loopback channelization with original transform RTL comparison, synthetic platform controls, actual SDK checks and preserved legacy products. Entire target/setting/platform matrix remains incomplete.','promoted':False,'source_snapshot':str(OUT/'source-snapshot/manifest.json')}
status['bridge_loopback_work']={'verification':str(OUT/'verification.json'),'verification_sha256':sha(OUT/'verification.json'),'full_matrix_complete':False}
status['next_observed_gap']={'target':'freechips.rocketchip.system.DefaultConfig','platforms':['f2','vitis'],'compiler_sha256':images['goldengate-circt']['sha256'],'diagnostics':['FPGA top shell: unrecognized diagnostic output: LibraryRocketHarness_ep_debug_req_ready_source','Vitis host assembly has an unimplemented retained bridge: firechip.goldengateimplementations.DMIBridgeModule'],'evidence':str(OUT/'library-replays.json'),'previous_reset_gap_fixed':True}
status['additional_observed_native_gaps'].append({'gap':'Original FASED CompleteConfig(None) default address/allocation/geometry','original_reference':str(ROOT/'.local/config-matrix/fased-default-edge-reference/verification.json'),'native_support_pending':True}) if not any(x.get('gap')=='Original FASED CompleteConfig(None) default address/allocation/geometry' for x in status['additional_observed_native_gaps']) else None
status['updated_utc']=verification['verified_utc'];status['last_goal_turn_classification']='progress';write(status_path,status)
print(json.dumps({k:verification[k] for k in ['passed','source_files_frozen','portable_ctests','unique_rtl_vectors','synthetic_compile_cases','sdk_header_typechecks','full_matrix_complete']}))

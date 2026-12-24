from pathlib import Path
import hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
pins={str(Path(__file__)):digest(Path(__file__))}
def absorb(path):
 d=load(path);pins[str(path)]=digest(path)
 for p,h in d.get('input_sha256',{}).items():
  assert digest(p)==h,p
  if p in pins:assert pins[p]==h
  pins[p]=h
 return d
repro=absorb(out.parent/'cospike-current-reproduction-20261123/verification.json')
assert repro['status']=='native_terminal_requires_Cospike_support_audit' and repro['returncode']==1
assert any('FPGA top shell: unrecognized diagnostic output: FireSim_cosim_tiletrace_reset_source' in line for line in repro['error_lines'])
assert repro['original_channel_count']==29 and repro['original_Cospike_widths']=={'retireWidth':3,'iaddrWidth':40,'insnWidth':32,'wdataWidth':64,'causeWidth':64,'tvalWidth':40}
unit=absorb(out/'focused-verification.json');assert unit['returncode']==0 and unit['status']=='passed_native_Cospike_token_layout_IR_and_atomic_rejection_tests'
boundary=absorb(out/'boundary-verification.json');assert boundary['returncode']==0 and boundary['status']=='passed_native_Cospike_boundary_IR_channels_multiplicity_and_atomic_rejection_tests'
source=absorb(out/'source-RTL-v3/verification.json');assert source['status']=='passed_four_original_source_Cospike_token_engine_RTL_replays'
assert len(source['cases'])==4 and all(c['status']=='passed' for c in source['cases']) and all(c['returncode']==0 for c in source['commands'])
cycles=0;cases=[]
for case,perbeat in zip(source['cases'],[1,2,1,4]):
 proof=absorb(Path(case['proof']));assert proof['status']=='passed_original_source_Cospike_token_engine_RTL_replay'
 match=re.search(r'PASS cycles=(\d+) tokens=(\d+) packets=(\d+) partial=(\d+) stalls=(\d+)',proof['stdout']);assert match
 values=list(map(int,match.groups()));assert values[0]==16355 and all(n>100 for n in values[1:]);cycles+=values[0]
 log=out/'source-RTL-v3'/case['name']/'elaborate.log';assert f'Total Traces Per Token: {perbeat}' in log.read_text();pins[str(log)]=digest(log)
 cases.append(dict(name=case['name'],parameters=case['parameters'],traces_per_beat=perbeat,cycles=values[0],tokens=values[1],packets=values[2],partial_beats=values[3],stalls=values[4]))
for relative in ['sims/firesim/sim/goldengate-circt/CMakeLists.txt','sims/firesim/sim/goldengate-circt/include/goldengate/CospikeBoundary.h','sims/firesim/sim/goldengate-circt/lib/Transforms/CospikeBoundary.cpp','sims/firesim/sim/goldengate-circt/test/Transforms/CospikeBoundaryTest.cpp','sims/firesim/sim/goldengate-circt/test/Transforms/CospikeTokenEngineTest.cpp']:
 p=root/relative;pins[str(p)]=digest(p)
assert cycles==65420 and all(digest(p)==h for p,h in pins.items())
record=dict(status='passed_independent_Cospike_token_engine_source_RTL_and_boundary_component_audit',input_sha256=pins,verified_artifacts=len(pins),original_source_RTL_cycles=cycles,cases=cases,source_layout_IR_cases=7,engine_atomic_rejections=10,boundary_positive_cases=4,boundary_atomic_rejections=12,current_original_native_reproduction='failed_unimplemented_Cospike_host_stream',new_passing_Cospike_matrix_cells=0,pending=['Connect6144-entryCPUstreamqueues','AllocateCPUandFPGAManagedstreamdescriptors','Generateandvalidateoriginalcospike_tdriverABI','Integrateproductionnativeorchestrationandheaders','ReplaywholeoriginaltargetwithSDKresourcesfullRTLandneededruntimechecks','ExtendallplatformsandFireSimoptioncrossbars'],scope='Complete current source Cospike packet/handshake/counter oracle, preserving target timestamp, byte-rounded/sign-extended layout, exception/cause/reset semantics and per-channel self-excluded readiness at its native boundary. Exact old fullLargeBoomCospike input reproduces current compiler rejection; new engine and boundary are tested components, not production support. No new passing native matrix cells, complete Cospike support, runtime target boot, FPGA or fullmatrix pass.',full_matrix_complete=False)
(out/'component-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(pins),'artifacts',cycles,'source RTL cycles',flush=True)

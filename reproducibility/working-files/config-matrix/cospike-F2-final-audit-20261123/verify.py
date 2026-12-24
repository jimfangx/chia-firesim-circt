from pathlib import Path
import hashlib,json,shlex,sys
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/tools'));import verify_resource_headers
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
receipts={
 'native':base/'cospike-production-F2-v2-20261123/verification.json',
 'components':base/'cospike-stream-integration-20261123/component-verification.json',
 'driver':base/'cospike-driver-integration-20261123/focused-v3.json',
 'control':base/'cospike-count-integration-20261123/focused-v1.json',
 'fidelity':base/'cospike-current-frontend-20261123/fidelity-verification.json'}
proofs={k:load(p) for k,p in receipts.items()}
assert proofs['native']['status']=='passed_original_BOOM_Cospike_F2_native_SDK_resources_and_full_RTL'
assert proofs['components']['status']=='passed_Cospike_engine_boundary_queues_shared_allocation_and_source_driver_ABI_components'
assert proofs['driver']['status']=='passed_live_Cospike_driver_hardware_routing_allocation_and_atomic_rejections'
assert proofs['control']['status']=='passed_Cospike_shared_control_stream_count_allocation_and_order_regressions'
assert proofs['fidelity']['status']=='passed_current99140_complete_original_Cospike_hardware_and_annotations_with_explicit_diagnostic_relocations'
archives={}
for n,key in [('cospike-token-engine-20261123/component-source-snapshots.json','source_snapshots'),('cospike-stream-integration-20261123/source-snapshots.json','source_snapshots'),('cospike-stream-integration-20261123/frozen-test-binaries.json','files'),('cospike-driver-integration-20261123/focused-snapshots.json','snapshots')]:
 for original,row in load(base/n)[key].items():archives[(original,row['sha256'])]=Path(row['archive'])
for row in proofs['components']['historical_source_versions']:archives[(row['original'],row['sha256'])]=Path(row['archive'])
pins={str(Path(__file__)):D(__file__)};resolved=[]
for k,p in receipts.items():
 pins[str(p)]=D(p)
 for name,h in proofs[k]['input_sha256'].items():
  f=Path(name)
  if not f.exists() or D(f)!=h:
   assert (name,h) in archives,('unresolved historical artifact',name,h)
   f=archives[(name,h)];assert D(f)==h;resolved.append(dict(original=name,archive=str(f),sha256=h))
  pins[str(f)]=h
native=proofs['native'];assert native['native_returncode']==native['SDK_returncode']==native['RTL_returncode']==0
assert native['target']=='firechip.chip.FireSimLargeBoomCospikeConfig' and native['platform']=='f2' and native['original_channels']==29
assert native['original_widths']==dict(retireWidth=3,iaddrWidth=40,insnWidth=32,wdataWidth=64,causeWidth=64,tvalWidth=40)
compiler=native['compiler'];assert D(compiler['path'])==compiler['sha256'];build=load(compiler['source_build_receipt'])
assert D(compiler['source_build_receipt'])==compiler['source_build_receipt_sha256'] and build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved']
# These production definitions must be precisely the independently exercised
# engine/boundary/queue/catalog/ABI implementations, not later compatible code.
source=root/'sims/firesim/sim/goldengate-circt'
for n in ['include/goldengate/CospikeConfig.h','lib/Transforms/CospikeTokenEngine.cpp','lib/Transforms/CospikeBoundary.cpp','lib/Transforms/CospikeStreamQueue.cpp','lib/Transforms/CPUStreamRead.cpp','lib/Support/CospikeHeader.cpp']:
 assert build['source_sha256'][n]==proofs['components']['input_sha256'][str(source/n)]
for name,proof in [('lib/Support/CospikeDriverHeader.cpp','driver'),('lib/Transforms/ControlAddressDecode.cpp','control')]:
 assert build['source_sha256'][name]==proofs[proof]['input_sha256'][str(source/name)]
candidate=receipts['native'].parent/'candidate';products,error=matrix.complete_files(candidate,'f2');assert not error and products==native['products']
original=Path(native['command'][1]).parent
for n in ['FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json']:
 assert native['input_sha256'][str(original/n)]==proofs['fidelity']['input_sha256'][str(original/n)]
header=(candidate/'FireSim-generated.const.h').read_text();assert header.count('new cospike_t(')==1 and '#include "bridges/cospike.h"' in header
protocol=load(candidate/'FireSim-generated.f2-cpu-stream-protocol.json');assert protocol['liveHierarchyAndPredicatesValidated'] and protocol['controlWriteStrobesValidated'] and protocol['pciReadsNonDestructive']
assert protocol['sources']==[dict(ackWriteValue=1,beatBytes=64,countAddress=504,index=0,name='COSPIKEBRIDGEMODULE_0_to_cpu_stream')]
dep=receipts['native'].parent/'sdk.d';dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);assert len(dependencies)==native['SDK_dependencies'] and any(p.endswith('/bridges/cospike.h') for p in dependencies)
for name in dependencies:assert native['input_sha256'][str(Path(name).resolve())]==D(name)
resource=verify_resource_headers.audit(original/'FireSim.fir',original/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
assert proofs['components']['source_packet_RTL_cycles']==65420 and proofs['components']['source_driver_ABI_variants']==3 and proofs['components']['source_and_native_SDK_compilations']==6
assert proofs['fidelity']['complete_definitions']==1567 and len(proofs['fidelity']['permitted_diagnostic_relocations'])==17 and len(proofs['fidelity']['negative_controls'])==5
for p in [dep,Path(compiler['source_build_receipt']),Path(compiler['path'])]:pins[str(p)]=D(p)
assert all(D(p)==h for p,h in pins.items())
record=dict(status='passed_independent_original_Cospike_F2_native_current_source_fidelity_SDK_resources_and_full_RTL_audit',input_sha256=pins,historical_versions_resolved_through_exact_archives=resolved,verified_artifacts=len(pins),native_receipt=str(receipts['native']),compiler_sha256=compiler['sha256'],target=native['target'],platform='f2',verified_cells=1,original_cores=1,original_retire_width=3,original_channels=29,complete_original_definitions=1567,complete_original_FIRRTL_lines=proofs['fidelity']['complete_FIRRTL_lines'],source_packet_RTL_cycles=65420,actual_SDK_dependencies=len(dependencies),actual_published_products=len(products),actual_full_RTL_returncode=0,source_diagnostic_relocations=17,scope='Original BOOM Cospike F2 baseline only, frozen ca89. Full original current99140 hardware/annotations fidelity with explicitly proved diagnostic relocations; source RTL packet and complete driver ABI plus live publication hardware/routing validation; actual full native, realSDK header dependency compile, resources and full synthesis FPGATop Verilator consumer. No target/trace/memory reduction. Four ordinary whole-target regression replays running separately; other platform/options/runtime/FPGA and complete crossbar remain pending.',full_matrix_complete=False)
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],record['verified_artifacts'],'artifacts',flush=True)

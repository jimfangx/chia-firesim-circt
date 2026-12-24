from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-catalog';src=r/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((w/'build-status.json').read_text());assert build['returncode']==0 and build['unchanged_during_build']
for path,digest in build['source_sha256'].items():assert sha(path)==digest,path
assert json.loads((w/'ctest-status.json').read_text())['returncode']==0
assert '16 atomic rejections' in (w/'ctest-detail.log').read_text()
regression=json.loads((w/'queued-regression-verification.json').read_text());assert regression['passed'] and regression['queued_byte_identical_products']==10
for row in regression['rows']:assert sha(row['reference'])==sha(row['candidate'])==row['sha256']
production=json.loads((w/'local-production-verification.json').read_text());assert production['passed'] and production['positive_production_boundaries']==3 and production['production_queue_and_fault_rejections']==5
for path,digest in production['evidence_sha256'].items():assert sha(path)==digest,path
reference=json.loads((w/'production-trace-reference.json').read_text());assert reference['returncode']==0
for name,digest in reference['snapshots'].items():assert sha(w/'production-trace-reference'/name)==digest
products=[]
for row in production['rows']:
 command=row['command'];assert sha(command[1])==row['source_sha256'];log=w/'local-production-catalogs'/(row['label']+'.log');assert log.exists()
 if row['accepted']:
  for suffix in ['.catalog.json','.mapped.mlir']:
   p=Path(command[2]+suffix);products.append(dict(path=str(p),sha256=sha(p),bytes=p.stat().st_size))
 else:assert 'FPGA TracerV source requires its unique raw constructor-matched producer before CPU buffering' in log.read_text()
local=json.loads((w/'local-scope-build.json').read_text());test=r/'.local/goldengate-circt-tests/goldengate-print-binding-test';mini=w/'local-scope-probe';assert sha(mini)==production['native_generator_sha256']==local['binary_sha256'];assert sha(test)==regression['native_generator_sha256'];assert sha(w/'build-status.json')==local['native_build_receipt_sha256']
objects=[]
for token in local['commands'][1]:
 if token.endswith('.o'):
  p=Path(token);p=p if p.is_absolute() else r/'.local/goldengate-circt-tests'/p;objects.append(dict(path=str(p),sha256=sha(p)))
old=json.loads((r/'.local/config-matrix/fpga-managed-fabric/verification.json').read_text());reused=[]
for name in ['lib/Transforms/FPGAManagedStream.cpp','lib/Transforms/FPGAManagedStreamEngine.cpp','lib/Transforms/FPGAManagedStreamFabric.cpp','include/goldengate/FPGAManagedStream.h','include/goldengate/FPGAManagedStreamEngine.h','include/goldengate/FPGAManagedStreamFabric.h']:
 p=src/name;assert old['native_source_sha256'][str(p)]==sha(p);reused.append(dict(path=str(p),sha256=sha(p)))
epoch=w/'epochs'/sha(test);epoch.mkdir(parents=True,exist_ok=False);files=[]
paths=[p for p in src.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.md','.cmake'] or p.name=='CMakeLists.txt')]
paths += [w/name for name in ['build.py','build-production-reference.py','build-production-trace-reference.py','check-regression.py','check-production.py','check-local-production.py','build-local-scope-probe.py','local-scope-probe.cpp','finalize.py']]+[test,mini]
for p in paths:
 dest=epoch/'files'/p.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);assert sha(dest)==sha(p);files.append(dict(original=str(p),snapshot=str(dest),sha256=sha(p),bytes=p.stat().st_size))
(epoch/'manifest.json').write_text(json.dumps(dict(files=files,standalone_verifier_linked_objects=objects),indent=2)+'\n')
scala=[r/'sims/firesim/sim/midas/src/main/scala/midas/widgets/PrintBridge.scala',r/'generators/firechip/goldengateimplementations/src/main/scala/TracerVBridge.scala',r/'sims/firesim/sim/midas/src/main/scala/midas/widgets/UsesBridgeStreams.scala',r/'sims/firesim/sim/midas/src/main/scala/midas/core/FPGATop.scala']
proof=dict(passed=True,scope='Automatic ordinary to-host Print/TracerV stream discovery and transactional engine/fabric binding, raw Print decoder generation, original-module preservation, and explicit rejection before CPU-buffered/unsupported source allocation. Selected real native producer boundaries; full platform integration remains pending.',native_source_sha256=build['source_sha256'],source_declaration_sha256={str(p):sha(p) for p in scala},unit_suites=5,unit_atomic_negatives=16,raw_print_decoder_modes_byte_identical=True,queued_byte_identical_products=10,real_production_boundaries=3,real_production_queue_and_fault_rejections=5,real_production_catalog=[dict(name='TRACERVBRIDGEMODULE_0_to_cpu_stream',depth=6144,widthBytes=64)],real_production_boundary_products=products,previous_source_verified_engine_fabric_implementations_unchanged=reused,native_generator_sha256=sha(test),production_verifier_sha256=sha(mini),source_executable_archive=str(epoch/'manifest.json'),source_executable_archive_sha256=sha(epoch/'manifest.json'),production_whole_compiler_hook_complete=False,global_control_allocation_and_driver_registry_complete=False,peer_fpga_qsfp_catalog_complete=False,platform_cdc_complete=False,vitis_compile_baseline_supported=False,full_matrix_complete=False,limitations=['Real TracerV probes consume U250-generated pre-CPU-queue producer boundaries; this is not a Vitis whole-platform compilation.','Incoming streams and unsupported streaming widget classes reject explicitly; peer-FPGA/QSFP discovery remains separate.','The standalone verifier links the same compiled implementations and uses local-scope, assume-verified module printing after complete input verification, avoiding repeated default printer work. The earlier slow diagnostic run remains separate.','Compiler main hooks, complete global widget/control allocation, final driver registry and platform CDC remain pending.'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
evidence=[w/name for name in ['build-status.json','ctest-status.json','ctest-detail.log','queued-regression-verification.json','production-trace-reference.json','local-scope-build.json','local-production-verification.json']];proof['evidence_sha256']={str(p):sha(p) for p in evidence};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Automatic catalog checkpoint verified: 5 suites, 16 atomic negatives, 10 identical products, 3 real raw stages and 5 real-stage rejections; archive',epoch,flush=True)

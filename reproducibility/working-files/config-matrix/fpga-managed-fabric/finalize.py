from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-fabric';src=r/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def checkmap(values):
 for path,digest in values.items():assert sha(path)==digest,('changed evidence',path)
build=json.loads((w/'build-status.json').read_text());assert build['returncode']==0 and build['unchanged_during_build'];checkmap(build['source_sha256'])
assert json.loads((w/'ctest-status.json').read_text())['returncode']==0
scala=json.loads((w/'reference-scalac.json').read_text());local=json.loads((w/'current-source-scalac.json').read_text());oldpath=r/'.local/config-matrix/fpga-managed-streams/reference-scalac-stable.json';old=json.loads(oldpath.read_text())
assert scala['returncode']==local['returncode']==old['returncode']==0 and scala['current_local_library_sources_compiled']
checkmap(local['source_sha256']);checkmap(scala['classpath_sha256']);checkmap(old['source_sha256']);checkmap(old['classpath_sha256'])
assert sha(r/'automation/config_matrix/reference/FPGAManagedFabricReference.scala')==scala['wrapper_sha256']
ref=json.loads((w/'reference-generations.json').read_text());fullref=json.loads((w/'full-engine-reference.json').read_text());assert fullref['passed']
for parent,rows in [('reference',ref),('full-engine-reference',fullref['rows'])]:
 for row in rows:
  assert row['returncode']==0
  for name,digest in row['products'].items():assert sha(w/parent/row['label']/name)==digest
  if parent=='full-engine-reference':
   assert row['engine_source_binding_sha256']==sha(oldpath) and row['fabric_source_binding_sha256']==sha(w/'current-source-scalac.json')
primitive=json.loads((w/'rtl-verification.json').read_text());full=json.loads((w/'full-engine-rtl-verification.json').read_text());assert primitive['passed'] and full['passed']
for row in primitive['rows']+full['rows']:assert row['passed'];checkmap(row['evidence_sha256'])
assert len(primitive['rows'])==5 and len(full['rows'])==2
assert next(row for row in primitive['rows'] if row['label']=='triple-echo')['echo_negative_detected']
coverage=lambda rows,keys:{key:sum(row['coverage'][key] for row in rows) for key in keys}
generator=r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-fabric-test';emitter=r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test';epoch=w/'epochs'/sha(generator);epoch.mkdir(parents=True,exist_ok=False);files=[]
paths=[p for p in src.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.md','.cmake'] or p.name=='CMakeLists.txt')]
paths+=[r/'automation/config_matrix/reference/FPGAManagedFabricReference.scala',r/'automation/config_matrix/reference/FPGAManagedStreamsReference.scala']
paths+=[w/name for name in ['build.py','build-reference.py','build-full-engine-reference.py','check-fabric-rtl.py','check-full-engine-rtl.py','finalize.py']]+[generator,emitter]
for folder in ['reference-classes-current-source']:
 paths+=list((w/folder).rglob('*.class'))
for path in paths:
 dest=epoch/'files'/path.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest);digest=sha(path);assert sha(dest)==digest;files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
(epoch/'manifest.json').write_text(json.dumps(dict(scope='Native source tree, test/emitter binaries, original-library class overrides, reference wrappers and verification producers.',files=files),indent=2)+'\n')
proof=dict(passed=True,scope='Native FPGA-managed AXI transport and attachment to the complete ordered engine, compared to original Scala controllers, MCRFile, AXI4Buffer/Xbar/IdIndexer/TLArbiter. Primitive all-pin held-token traces and complete-engine causal MMIO/AXI traces are reported separately.',native_source_sha256=build['source_sha256'],native_generator_sha256=sha(generator),rtl_emitter_sha256=sha(emitter),native_unit_suites=4,primitive_geometries=7,primitive_atomic_negatives=6,primitive_rtl_cases=5,primitive_coverage=coverage(primitive['rows'],['cycles','checks','input_transfers','output_transfers','reset_pulses']),physical_id_echo_negative_detected=True,complete_engine_rtl_cases=2,complete_engine_coverage=coverage(full['rows'],['cycles','checks','words','aw','b','mmio_writes','mmio_reads']),complete_engine_max_outstanding={row['label']:row['coverage']['max_outstanding'] for row in full['rows']},source_library_overrides_compiled=True,source_executable_archive=str(epoch/'manifest.json'),source_executable_archive_sha256=sha(epoch/'manifest.json'),production_automatic_bridge_catalog_complete=False,platform_cdc_complete=False,full_platform_engine_complete=False,vitis_compile_baseline_supported=False,full_matrix_complete=False,limitations=['Primitive channels are independently driven held tokens; causal transactions are checked only by the complete-engine workload.','Two-state Verilator startup with explicit resets and selected directed/random traffic; no arbitrary-initial-state or formal whole-platform equivalence.','The source indexer requires extra ID bits to return as AXI echo when logical IDs exceed physical width; fixed platform bundles need independent validation.','Active-top bridge stimuli are explicit pass-through fixture ports. Production bridge discovery/selection, platform CDC and Vitis shell integration remain pending.'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
evidence=[w/name for name in ['build-status.json','ctest-status.json','ctest-detail.log','current-source-scalac.json','reference-scalac.json','reference-generations.json','full-engine-reference.json','rtl-verification.json','full-engine-rtl-verification.json']]+[oldpath]
proof['evidence_sha256']={str(p):sha(p) for p in evidence};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Verified fabric checkpoint',proof['primitive_coverage'],proof['complete_engine_coverage'],'archive',epoch,flush=True)

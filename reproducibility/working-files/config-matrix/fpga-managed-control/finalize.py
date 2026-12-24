from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';native=r/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
catalog=json.loads((r/'.local/config-matrix/fpga-managed-catalog/verification.json').read_text());assert catalog['passed']
for path,digest in catalog['native_source_sha256'].items():assert sha(path)==digest,path
old_archive=Path(catalog['source_executable_archive']);assert sha(old_archive)==catalog['source_executable_archive_sha256']
old_objects={row['path']:row['sha256'] for row in json.loads(old_archive.read_text())['standalone_verifier_linked_objects']}
build=json.loads((w/'native-build.json').read_text());run=json.loads((w/'production-run.json').read_text());production=json.loads((w/'production.json').read_text())
assert run['returncode']==0 and production['passed'] and production['atomicNegatives']==4 and production['sources']==2 and len(production['widgets'])==12
assert sha(w/'control-probe')==build['binary_sha256']==run['binary_sha256']
objects=[]
for command in [build['commands'][-1],json.loads((w/'allocation-build.json').read_text())['commands'][-1]]:
 for token in command:
  if not token.endswith('.o'):continue
  p=Path(token);p=p if p.is_absolute() else r/'.local/goldengate-circt-tests'/p;digest=sha(p)
  if p.parent!=w:assert old_objects[str(p)]==digest,p
  objects.append(dict(path=str(p),sha256=digest))
allocation=json.loads((w/'allocation-verification.json').read_text());assert allocation['passed'] and len(allocation['cases'])==7
assert sha(w/'allocation-probe')==json.loads((w/'allocation-build.json').read_text())['binary_sha256']
for row in allocation['cases']:
 assert row['passed']
 for path,digest in row['evidence_sha256'].items():assert sha(path)==digest,path
assert sha(w/'check-allocation.py')==allocation['producer_sha256']
source_map_path=w/'allocation-cases/production-rocket-print/result.json';source_map=json.loads(source_map_path.read_text());assert source_map['passed'] and source_map['regions']==production['regions']
for path,digest in source_map['evidence_sha256'].items():assert sha(path)==digest,path
header=json.loads((w/'header-verification.json').read_text());assert header['passed'] and header['register_addresses']==14
for row in header['rows']:
 header_path=w/'production.engine.const.h' if row['label']=='native' else w/'allocation-cases/production-rocket-print/source-engine.const.h'
 assert sha(header_path)==row['header_sha256']
 assert sha(w/(row['label']+'-header-check'))==row['binary_sha256']
assert (w/'source-driver-records.tsv').read_bytes()==(w/'native-driver-records.tsv').read_bytes()
reference=json.loads((w/'source-reference.json').read_text());assert reference['returncode']==0
for name,digest in reference['products'].items():assert sha(w/'source-reference'/name)==digest
assert sha(reference['command'][0])==reference['compiler_sha256']
for name,digest in reference['inputs'].items():assert sha(Path(reference['input_directory'])/name)==digest
scala=json.loads((w/'reference-scalac.json').read_text());assert scala['returncode']==0
wrapper=r/'automation/config_matrix/reference/FPGAManagedControlReference.scala';assert sha(wrapper)==scala['source_sha256']
dependencies=[r/'.local/config-matrix/fpga-managed-streams/reference-scalac-stable.json',r/'.local/config-matrix/fpga-managed-fabric/current-source-scalac.json']
for receipt in dependencies:
 d=json.loads(receipt.read_text())
 for path,digest in d.get('source_sha256',{}).items():assert sha(path)==digest,path
new_sources=[native/'include/goldengate/FPGAManagedControl.h',native/'lib/Transforms/FPGAManagedControl.cpp',native/'test/Transforms/FPGAManagedControlTest.md',wrapper]
epoch=w/'epochs'/sha(w/'control-probe');epoch.mkdir(parents=True,exist_ok=False)
paths=new_sources+[p for p in w.iterdir() if p.is_file() and (p.suffix in ['.py','.cpp','.json','.log','.tsv','.h'] or p.name in ['control-probe','allocation-probe','native-header-check','source-header-check'])]
paths += list((w/'reference-classes').rglob('*.class'))
paths += [p for p in (w/'allocation-cases').rglob('*') if p.is_file() and p.suffix in ['.json','.log','.tsv','.h']]
files=[]
for p in dict.fromkeys(paths):
 dest=epoch/'files'/p.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);digest=sha(p);assert sha(dest)==digest
 files.append(dict(original=str(p),snapshot=str(dest),sha256=digest,bytes=p.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=objects,reused_native_source_archive=str(old_archive),reused_native_source_archive_sha256=sha(old_archive),source_library_receipts={str(p):sha(p) for p in dependencies}),indent=2)+'\n')
evidence=[w/'native-build.json',w/'allocation-build.json',w/'production-run.json',w/'production.json',w/'allocation-verification.json',source_map_path,w/'header-verification.json',w/'source-reference.json',w/'reference-scalac.json']
proof=dict(passed=True,scope='Complete ordinary FPGA-managed control registration and allocation from actual raw Print/TracerV production producers and materialized native banks; original Scala HasWidgets map, real engine header and atomic failures. Selected control allocation checkpoint, without global dispatch or whole-platform integration.',native_source_sha256={str(p):sha(p) for p in new_sources},reused_native_source_archive=str(old_archive),reused_native_source_archive_sha256=sha(old_archive),production_widgets=12,production_stream_sources=2,production_atomic_negatives=4,original_haswidgets_allocation_cases=8,original_64_source_12_bit_capacity_rejection=True,original_64_source_13_bit_capacity_acceptance=True,allocated_engine_region=header['global_engine_region'],compiled_header_register_address_comparisons=14,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),evidence_sha256={str(p):sha(p) for p in evidence},compiler_main_hook_complete=False,cmake_integration_complete=False,global_control_dispatch_complete=False,complete_bridge_driver_registry_complete=False,platform_cdc_complete=False,vitis_compile_baseline_supported=False,full_matrix_complete=False,limitations=['Production inputs use U250-generated pre-host producer and independent complete bank snapshots; this is not a Vitis or other FPGA platform whole compile.','Non-stream Scala oracle widgets are register-only banks with counts independently validated from native implementations. Their runtime behavior is outside this allocation oracle.','The production snapshot precedes output headers; the verifier adds an empty header destination before native engine constructor emission.','Incoming/peer-FPGA/QSFP sources, final bridge drivers and platform CDC remain separate.','New implementation is built through an independent verifier to preserve active existing verification producers. Compiler main and CMake are unchanged.'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('control checkpoint: 12 production widgets, 8 source allocation comparisons, 4 atomic negatives, 14 header addresses;',manifest,flush=True)

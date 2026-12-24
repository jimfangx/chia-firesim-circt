from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-router';native=r/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
catalog=json.loads((r/'.local/config-matrix/fpga-managed-catalog/verification.json').read_text());assert catalog['passed']
for path,digest in catalog['native_source_sha256'].items():assert sha(path)==digest,path
old_archive=Path(catalog['source_executable_archive']);assert sha(old_archive)==catalog['source_executable_archive_sha256']
old_objects={row['path']:row['sha256'] for row in json.loads(old_archive.read_text())['standalone_verifier_linked_objects']}
build=json.loads((w/'native-build.json').read_text());assert sha(w/'router-probe')==build['binary_sha256']
for path,digest in build['source_sha256'].items():assert sha(path)==digest,path
reference=json.loads((w/'reference-scalac.json').read_text());assert reference['returncode']==0
for path,digest in reference['source_sha256'].items():assert sha(path)==digest,path
generation=json.loads((w/'generation.json').read_text());assert generation['passed'] and len(generation['cases'])==6
before=json.loads((w/'generation-before-overflow-guard.json').read_text());preserved=[]
for old,new in zip(before['cases'],generation['cases']):
 assert old['label']==new['label']
 for path,digest in new['products_sha256'].items():
  assert sha(path)==digest,path
  if path.endswith(('native.mlir','native.sv')):assert digest==old['products_sha256'][path];preserved.append(dict(path=path,sha256=digest))
rtl=json.loads((w/'rtl-verification.json').read_text());assert rtl['passed'] and len(rtl['cases'])==6
coverage={};binaries=[]
for row in rtl['cases']:
 assert row['passed']
 for path,digest in row['evidence_sha256'].items():assert sha(path)==digest,path
 for key,value in row['coverage'].items():
  if not key.startswith('max_'):coverage[key]=coverage.get(key,0)+value
 binary=w/'cases'/row['label']/'obj/Vtb';binaries.append(binary)
 assert 'Verilog $finish' in (binary.parent.parent/'run.log').read_text()
assert next(x for x in rtl['cases'] if x['label']=='triple')['wrong_tag_negative_detected']
for label,limit in [('single',1),('triple',3),('seventeen',17),('full-tags',1),('split-tags',1),('high-address',3)]:
 row=next(x for x in rtl['cases'] if x['label']==label);assert row['coverage']['max_aw_id0']==limit and row['coverage']['max_ar_id0']==limit
neg=json.loads((w/'negative-verification.json').read_text());assert neg['passed'] and neg['atomic_negatives']==16 and neg['unsigned_64bit_extremes']
assert sha(w/'negative-probe')==neg['binary_sha256'];assert sha(w/'router-negative-probe.cpp')==neg['source_sha256']
objects=[]
for command in [build['commands'][-1],neg['commands'][-1]]:
 for token in command:
  if not token.endswith('.o'):continue
  p=Path(token);p=p if p.is_absolute() else r/'.local/goldengate-circt-tests'/p;digest=sha(p)
  if p.parent!=w:assert old_objects[str(p)]==digest,p
  objects.append(dict(path=str(p),sha256=digest))
emitter=r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test';fabric=json.loads((r/'.local/config-matrix/fpga-managed-fabric/verification.json').read_text());assert sha(emitter)==fabric['rtl_emitter_sha256']
new_sources=[native/'include/goldengate/FPGAManagedControlRouter.h',native/'lib/Transforms/FPGAManagedControlRouter.cpp',native/'test/Transforms/FPGAManagedControlRouterTest.md',r/'automation/config_matrix/reference/FPGAManagedControlRouterReference.scala']
epoch=w/'epochs'/sha(w/'router-probe');epoch.mkdir(parents=True,exist_ok=False)
paths=new_sources+[Path(p) for p in reference['source_sha256']]+[p for p in w.iterdir() if p.is_file() and (p.suffix in ['.py','.cpp','.json','.log'] or p.name in ['router-probe','negative-probe'])]+binaries
paths += list((w/'reference-classes').rglob('*.class'))
paths += [p for p in (w/'cases').rglob('*') if p.is_file() and 'obj' not in p.parts and p.suffix in ['.json','.log','.tsv','.sv','.v','.mlir']]
files=[]
for p in dict.fromkeys(paths):
 dest=epoch/'files'/p.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);digest=sha(p);assert sha(dest)==digest
 files.append(dict(original=str(p),snapshot=str(dest),sha256=digest,bytes=p.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=objects,reused_native_source_archive=str(old_archive),reused_native_source_archive_sha256=sha(old_archive)),indent=2)+'\n')
proof=dict(passed=True,scope='Parameterized ordinary FPGA-managed NastiRouter, compared at every public valid/ready and each valid payload against freshly compiled original NastiRouter/ReorderQueue/HellaPeekingArbiter sources. Causal independent stalled/burst request and responder queues, error endpoint, reset and repeated-ID limits; component only.',native_source_sha256={str(p):sha(p) for p in new_sources},source_implementation_sha256=reference['source_sha256'],reused_native_source_archive=str(old_archive),reused_native_source_archive_sha256=sha(old_archive),rtl_cases=6,rtl_coverage=coverage,coverage_metric_note='checks counts visited per-output comparison sites per cycle; invalid payload comparisons are gated off. All valid/ready outputs are checked every cycle.',observed_per_id_limits={row['label']:dict(aw=row['coverage']['max_aw_id0'],ar=row['coverage']['max_ar_id0']) for row in rtl['cases']},wrong_response_id_negative_detected=True,atomic_negatives=16,unsigned_64bit_address_extremes_construct_and_verify=True,overflow_guard_preserves_all_12_checked_native_products=preserved,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),rtl_emitter_sha256=sha(emitter),tool_sha256={str(p):sha(p) for p in [r/'.conda-env/bin/verilator',r/'.conda-env/bin/verilator_bin',Path('/usr/bin/c++')]},production_widget_binding_complete=False,compiler_main_hook_complete=False,cmake_integration_complete=False,complete_bridge_driver_registry_complete=False,platform_cdc_complete=False,vitis_compile_baseline_supported=False,full_matrix_complete=False,limitations=['Component router slave interfaces use causal synthetic responders, not complete production widget banks. Binding all banks and allocated driver validation remain pending.','Two-state Verilator startup with explicit resets and selected directed/random traffic; no arbitrary-initial-state or formal whole-platform equivalence.','The current Verilator transactor uses constant queue indices and explicit deletion to avoid stale queue temporaries and dead-return pop elimination. Earlier failing harness traces are retained.','Tracker route data is dead in the original router; only ready/matches and assertions are implemented. Original per-tag occupancy, wide split-tag identity, AW route data and full channel payloads remain live.','New implementation is built independently to preserve active existing verification producers; compiler main/CMake and the production compiler remain unchanged.'],evidence_sha256={str(p):sha(p) for p in [w/'native-build.json',w/'reference-scalac.json',w/'generation.json',w/'generation-before-overflow-guard.json',w/'negative-verification.json',w/'rtl-verification.json']},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('router checkpoint',len(rtl['cases']),'RTL cases',coverage,'16 atomic negatives; archive',manifest,flush=True)

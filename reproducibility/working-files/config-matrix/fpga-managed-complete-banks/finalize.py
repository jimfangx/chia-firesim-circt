from pathlib import Path
import datetime,hashlib,json,re,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-complete-banks';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
parent=read(r/'.local/config-matrix/fpga-managed-seven-banks/verification.json');archive=Path(parent['source_executable_archive']);assert parent['passed'] and sha(archive)==parent['source_executable_archive_sha256'];assert read(r/'.local/config-matrix/fpga-managed-seven-banks/archive-validation.json')['passed']
cmake=read(w/'cmake-build.json');assert cmake['returncode']==0 and cmake['unchanged_during_build'] and cmake['protected_artifacts_preserved']
full=read(w/'first-full-cmake-build.json');assert full['returncode']==0 and full['unchanged_during_build'] and full['protected_artifacts_preserved'];assert full['binary_sha256'][str(b/'goldengate-circt')]==sha(b/'goldengate-circt')
for name,digest in cmake['source_sha256'].items():assert sha(name)==digest,name
build=read(w/'build.json');run=read(w/'run.json');production=read(w/'production.json');assert run['returncode']==0 and run['binary_preserved'] and production['passed'];assert production['boundWidgets']==12 and production['unboundWidgets']==0 and production['globalRegions']==12 and production['completeControlBindingValidated'];assert production['constructorsPreserved']==9 and production['originalModulesPreserved']==1498
assert sha(w/'production-probe')==run['binary_sha256']==build['binary_sha256']
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
for name,digest in run['input_sha256'].items():assert sha(name)==digest,name
for name,digest in build['object_sha256'].items():assert sha(name)==digest,name
for name in ['regions','registration','sources']:assert (w/('production.'+name+'.tsv')).read_bytes()==(r/'.local/config-matrix/fpga-managed-seven-banks'/('production.'+name+'.tsv')).read_bytes(),name
legacy=read(w/'legacy-reference.json');assert legacy['passed'] and legacy['compiler_sha256']=='41c52bf9526903fb6597a8b6e703d91c0c6351196df759871f29a60a1db6006c';assert sha(legacy['late_ir'])==legacy['late_ir_sha256']
headers=read(w/'header-verification.json');assert headers['passed'] and headers['complete_bank_definitions_match_legacy'] and headers['no_imported_catalog_definitions'] and headers['complete_control_binding_validated'];assert len(headers['byte_identical_products'])==4
assert headers['reference_sha256']==legacy['late_ir_sha256']
assert sha(w/'check-headers')==headers['binary_sha256'] and sha(w/'check-headers.cpp')==headers['source_sha256'] and sha(w/'production.mlir')==headers['input_sha256']
for name,digest in headers['byte_identical_products'].items():assert sha(name)==digest,name
match=re.search(r'Exact complete bank/engine definitions match legacy producer: (\d+) modules',(w/'headers.log').read_text());assert match;equivalent=int(match[1]);assert equivalent>=27
ctests=read(w/'ctest-status.json');assert ctests['passed'] and ctests['completed']==ctests['expected']==7
for name,row in ctests['results'].items():assert row['returncode']==0 and row['binary_preserved'] and sha(b/(name+'-test'))==row['binary_sha256'],name
for name,engine in [('simulation-master','GGSimulationMasterBank'),('tsi-token','GGTSITokenEngine'),('blockdev-token','GGBlockDevTokenEngine'),('blockdev-write-latency','GGBlockDevWriteLatencyPipe'),('fased-token','GGFASEDTokenEngine')]:assert 'PASS selected boundary '+engine+':' in (w/(name+'-LastTest.log')).read_text(),name
for name,prefix in [('tsi-multi','GGTSITokenEngine_'),('fased-multi-token','GGFASEDTokenEngine_')]:
 text=(w/(name+'-LastTest.log')).read_text()
 for index in [1,3,7]:assert 'PASS selected boundary '+prefix+str(index)+':' in text,(name,index)
regression=read(w/'main-regression-verification.json');assert regression['passed'] and len(regression['byte_identical_products'])==11 and len(regression['path_only_products'])==1;assert regression['compiler_sha256']==sha(b/'goldengate-circt')
jar=r/'.classpath_cache/firechip.jar';assert sha(jar)=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
objects={}
for cmd in [build['commands'][1],headers['commands'][1]]:
 for token in cmd:
  if token.endswith('.o'):
   path=Path(token);path=path if path.is_absolute() else b/path;objects[str(path)]=sha(path)
epoch=w/'epochs'/sha(w/'production-probe');epoch.mkdir(parents=True,exist_ok=False)
paths=[p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h','.tsv','.mlir']]
paths += [Path(name) for name in cmake['source_sha256']]
paths += [Path(name) for name in run['input_sha256']]
paths += [Path(legacy['late_ir'])]+[w/'legacy-reference'/name for name in legacy['products']]
paths += [w/'main-regression'/name for name in regression['current_products']]
paths += [w/'production-probe',w/'check-headers',b/'goldengate-circt']+[b/(name+'-test') for name in ctests['results']]
paths += list((r/'sims/firesim/sim/goldengate-circt/test/Transforms').glob('SelectedBoundaryChecks.md'))
paths += list((w/'before').glob('*'))
files=[]
for path in sorted(set(paths)):
 if not path.is_file():continue
 dest=epoch/'files'/path.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest);digest=sha(path);assert sha(dest)==digest
 files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=objects,parent_archive=str(archive),parent_archive_sha256=sha(archive),native_source_sha256=cmake['source_sha256']),indent=2)+'\n')
proof=dict(passed=True,scope='Selected instrumented Rocket U250+Print producer replay: all twelve actual widget banks and functional engines constructed natively and connected through the original Scala-validated global allocation. No catalog bank import or fabricated legacy bound phase. Complete control binding and existing Print/TracerV/engine collateral validated; full platform assembly and remaining driver integration are separate.',production=production,functional_suites=7,selected_boundary_suites=7,selected_multi_bridge_counts=[2,4,8],complete_definitions_matching_legacy=equivalent,actual_cmake_main_implementations=True,source_registration_and_regions_unchanged=True,engine_print_trace_collateral_byte_identical=True,bridge_driver_validation_read_only=True,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),evidence_sha256={str(w/name):sha(w/name) for name in ['cmake-build.json','build.json','run.json','production.json','header-verification.json','ctest-status.json','main-regression-verification.json','legacy-reference.json']},remaining_widget_banks=[],complete_control_binding_complete=True,complete_driver_registry_complete=False,compiler_main_fpga_selection_complete=False,platform_memory_assembly_complete=False,platform_cdc_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(manifest),archive_sha256=sha(manifest),snapshots=len(files),linked_objects=len(objects)),indent=2)+'\n')
print('Twelve-bank checkpoint validated:',len(files),'snapshots;',equivalent,'complete matching bank/engine definitions;',len(objects),'Main objects',flush=True)

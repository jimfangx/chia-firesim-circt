from pathlib import Path
import json,hashlib,datetime,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-routing';base=r/'.local/config-matrix/fpga-managed-routing';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
parent=read(base/'verification.json');assert parent['passed'];library=Path(parent['source_executable_archive']);assert sha(library)==parent['source_executable_archive_sha256'];manifest=read(library);sourceMap={(row['original'],row['sha256']):row['snapshot'] for row in manifest['files']+manifest['reused_source_files']};oldObjects={row['path']:row['sha256'] for row in manifest['linked_objects']}
run=read(w/'run.json');production=read(w/'production.json');assert run['returncode']==0 and production['passed'] and production['boundWidgets']==3 and production['unboundWidgets']==9 and production['originalModulesPreserved']==1400 and production['constructorsPreserved']==9 and production['completeDriverEmissionRejected'];assert sha(w/'production-probe')==run['binary_sha256']
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build'] and build['protected_artifacts_preserved']
for field in ['source_sha256','protected_sha256','binary_sha256']:
 for name,digest in build[field].items():assert sha(name)==digest,name
ctest=read(w/'ctest-status.json');assert ctest['returncode']==0 and ctest['tests']==1;detail=(w/'ctest-detail.log').read_text();assert '"parsed_native_directions":2' in detail and '"changed_child_rejections":2' in detail
main=read(w/'main-regression-verification.json');assert main['passed'] and len(main['byte_identical_products'])==11 and len(main['path_only_products'])==1 and main['compiler_sha256']==sha(b/'goldengate-circt')
for name,digest in main['current_products'].items():assert sha(w/'main-regression'/name)==digest,name
printRun=read(w/'print-run.json');driver=read(w/'print-driver.json');abi=read(w/'print-constructor-verification.json');assert printRun['returncode']==0 and printRun['input_sha256']==sha(w/'production.mlir') and printRun['binary_sha256']==sha(base/'print-header-probe');assert driver['passed'] and driver['atomicNegatives']==6 and abi['passed'] and abi['constructor']==driver['expectedConstructor']
for suffix in ['const.h','decoders.h']:assert (w/('print-driver.'+suffix)).read_bytes()==(base/('print-driver.'+suffix)).read_bytes()
for field in ['runtime_header_sha256','evidence_sha256']:
 for name,digest in abi[field].items():assert sha(name)==digest,name
catalog=read(w/'catalog-build.json');assert catalog['source_sha256']==sha(r/'sims/firesim/sim/goldengate-circt/lib/Transforms/ControlCatalog.cpp') and catalog['object_sha256']==sha(w/'catalog.o')
objects=[]
for token in read(w/'build.json')['commands'][-1]:
 if not token.endswith('.o'):continue
 path=Path(token);path=path if path.is_absolute() else b/path;digest=sha(path)
 if path.parent!=w and str(path) in oldObjects:assert oldObjects[str(path)]==digest,path
 elif path.parent!=w:assert path==b/'CMakeFiles/goldengate-circt.dir/lib/Transforms/TracerVTriggerConfig.cpp.o',path
 objects.append(dict(path=str(path),sha256=digest))
epoch=w/'epochs'/sha(w/'production-probe');epoch.mkdir(parents=True,exist_ok=False);paths=[];reused=[]
for name,digest in build['source_sha256'].items():
 old=sourceMap.get((name,digest))
 if old:assert sha(old)==digest;reused.append(dict(original=name,snapshot=old,sha256=digest))
 else:paths.append(Path(name))
paths += [p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h','.mlir','.tsv']]
paths += [w/'production-probe',w/'print-constructor']+[Path(name) for name in build['binary_sha256']]
paths += [p for folder in ['before-import-fix','initial-test-wrong-constant-attribute'] for p in (w/folder).iterdir() if p.is_file() and p.suffix in ['.cpp','.json','.log']]
files=[]
for path in dict.fromkeys(paths):
 dest=epoch/'files'/path.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest);digest=sha(path);assert sha(dest)==digest;files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
archive=epoch/'manifest.json';archive.write_text(json.dumps(dict(files=files,reused_source_files=reused,linked_objects=objects,parent_archive=str(library),parent_archive_sha256=sha(library)),indent=2)+'\n')
proof=dict(passed=True,scope='Selected actual raw TracerV trigger bank and control adapter connected alongside Print and the ordinary FPGA-managed engine. This is a real producer/control construction replay with nine explicit unbound widget lanes, not complete platform integration.',production=production,parser_import_regression=dict(parsed_native_directions=2,changed_child_hardware_rejections=2),print_atomic_negatives=6,print_constructor_unchanged=True,complete_compiler_preservation=dict(byte_identical_products=11,path_only_products=1,compiler_sha256=main['compiler_sha256']),source_executable_archive=str(archive),source_executable_archive_sha256=sha(archive),evidence_sha256={str(w/name):sha(w/name) for name in ['run.json','production.json','build.json','catalog-build.json','cmake-build.json','ctest-status.json','main-regression-verification.json','print-run.json','print-driver.json','print-constructor-verification.json']},complete_driver_registry_complete=False,allocated_tracerv_driver_complete=False,compiler_main_fpga_selection_complete=False,platform_cdc_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files+reused:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(archive),archive_sha256=sha(archive),verified_snapshot_files=len(files)+len(reused),verified_linked_objects=len(objects)),indent=2)+'\n');print('Real TracerV control checkpoint: 3 bound, 9 explicit; parser regression, Print ABI and compiler preservation pass;',len(files)+len(reused),'snapshots validated',flush=True)

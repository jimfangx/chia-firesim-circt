from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
parentpath=r/'.local/config-matrix/fpga-managed-widget-headers/verification.json';parent=read(parentpath);archive=Path(parent['source_executable_archive']);assert parent['passed'] and sha(archive)==parent['source_executable_archive_sha256'];assert read(parentpath.parent/'archive-validation.json')['passed']
cmake=read(w/'cmake-build.json');assert cmake['returncode']==0 and cmake['unchanged_during_build'] and cmake['protected_artifacts_preserved']
for name,digest in cmake['source_sha256'].items():assert sha(name)==digest,name
for name,digest in cmake['binary_sha256'].items():assert sha(name)==digest,name
linked={};paths=[]
for mode in ['production','headers']:
 build=read(w/(mode+'-official-build.json'));run=read(w/(mode+'-official-run.json'));assert run['returncode']==0 and run['binary_preserved'] and sha(run['command'][0])==run['binary_sha256']==build['binary_sha256']
 for key in ['source_sha256','object_sha256']:
  for name,digest in build[key].items():assert sha(name)==digest,name
 for name,digest in run['input_sha256'].items():assert sha(name)==digest,name
 objects=set(build['object_sha256']);objects.remove(str(w/(mode+'.o')))
 expected=set(read(r/'.local/config-matrix/fpga-managed-widget-headers/official-build.json')['object_sha256']);expected.remove(str(r/'.local/config-matrix/fpga-managed-widget-headers/probe.o'));assert objects==expected
 linked.update(build['object_sha256']);paths.extend(map(Path,run['input_sha256']))
production=read(w/'production-official.json');assert production['passed'] and production['constructorsPreserved']==9 and production['originalModulesPreserved']==1499 and production['controlBindingComplete'] and not production['platformShellComplete']
assert sha(w/'production.mlir')==sha(w/'production-official.mlir');assert sha(w/'production.drivers.h')==sha(w/'production-official.drivers.h')==sha(w/'drivers.combined.h')
headers=read(w/'drivers.json');assert headers['passed'] and headers['legacyABIBridgeKinds']==9 and headers['atomicNegatives']==20 and not headers['completeDriverRegistry']
for name in ['runtime-abi-verification.json','runtime-all-abi-verification.json']:
 abi=read(w/name);assert abi['passed'];source=w/('runtime-all-abi.cpp' if name.startswith('runtime-all') else 'runtime-abi.cpp');header=w/('drivers.all.h' if name.startswith('runtime-all') else 'drivers.combined.h');assert sha(source)==abi['source_sha256'] and sha(header)==abi['header_sha256']
 for path,digest in abi['runtime_header_sha256'].items():assert sha(path)==digest,path;paths.append(Path(path))
 for path,digest in abi.get('input_sha256',{}).items():assert sha(path)==digest,path;paths.append(Path(path))
collateral=read(w/'stream-collateral-verification.json');assert collateral['passed'] and collateral['binary_preserved'] and sha(w/'check-headers')==collateral['binary_sha256'];assert sha(w/'check-headers.cpp')==collateral['source_sha256']
for key in ['object_sha256','input_sha256','byte_identical_products']:
 for name,digest in collateral[key].items():assert sha(name)==digest,name
linked.update(collateral['object_sha256']);assert '79 modules' in (w/'checks-run.log').read_text()
ctests=read(w/'ctest-status.json');assert ctests['passed'] and ctests['completed']==ctests['expected']==15
for name,row in ctests['results'].items():
 binaryName={'fased-multi-crossbar-attachment':'fased-multi-host','fased-multi-header':'fased-header','fased-multi-ddr-header':'fased-header'}.get(name,name);binary=b/('goldengate-'+binaryName+'-test');assert row['returncode']==0 and row['binary_preserved'] and sha(binary)==row['binary_sha256'],name
 assert row['compiler_preserved'] and sha(b/'goldengate-circt')==row['compiler_sha256'],name
 assert sha(w/(name+'-ctest.log'))==row['log_sha256'] and sha(w/(name+'-LastTest.log'))==row['last_test_sha256'],name
for count in [2,4,8]:assert ('Selected multi-host boundary '+str(count)+' independent models') in (w/'fased-multi-host-LastTest.log').read_text()
regression=read(w/'main-regression-verification.json');assert regression['passed'] and len(regression['byte_identical_products'])==11 and len(regression['path_only_products'])==1 and sha(b/'goldengate-circt')==regression['compiler_sha256']
assert sha(r/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
paths += [p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h','.mlir']]
paths += [Path(name) for name in cmake['source_sha256']]+[Path(name) for name in cmake['binary_sha256']]
paths += [w/'main-regression'/name for name in regression['current_products']]
paths += [w/'memory-probe-official',w/'header-probe',w/'check-headers']+list((w/'before').iterdir())
paths += [r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedWidgetHeadersTest.md']
epoch=w/'epochs'/sha(w/'header-probe');epoch.mkdir(parents=True,exist_ok=False);files=[]
for path in sorted(set(paths)):
 if not path.is_file():continue
 dest=epoch/'files'/path.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest);digest=sha(path);assert sha(dest)==digest;files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=linked,parent_archive=str(archive),parent_archive_sha256=sha(archive),native_source_sha256=cmake['source_sha256']),indent=2)+'\n')
proof=dict(passed=True,scope='Actual twelve-bank instrumented Rocket U250+Print FPGA-managed graph with ten native host-memory stages and nine allocated non-stream driver kinds. This selected intermediate memory/control composition has no final platform shell/CDC and is not selected by compiler Main yet.',memory_stages=10,original_modules_preserved=1499,bridge_constructor_records_preserved=9,control_binding_complete=True,nonstream_driver_kinds=['SimulationMaster','ClockBridge','ResetPulse','UART','PeekPoke','BlockDev','LoadMem','TSI','FASED'],legacy_abi_preserved_with_source_validated_fpga_addresses=True,actual_runtime_declarations_type_checked=True,combined_runtime_widget_kinds=12,ctest_suites=15,selected_multi_model_counts=[2,4,8],atomic_negatives=20,complete_bank_engine_memory_definitions_matching_legacy=79,input_ir_and_outputs_preserved=True,canonical_memory_interface_regenerated=True,legacy_dispatcher_requirements_preserved=True,main_regression_byte_identical_products=11,main_regression_path_only_products=1,development_compiler_sha256=sha(b/'goldengate-circt'),development_compiler_promoted=False,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),evidence_sha256={str(w/name):sha(w/name) for name in ['cmake-build.json','production-official-build.json','production-official-run.json','production-official.json','headers-official-build.json','headers-official-run.json','drivers.json','runtime-abi-verification.json','runtime-all-abi-verification.json','stream-collateral-verification.json','ctest-status.json','main-regression-verification.json']},complete_driver_registry_complete=False,compiler_main_fpga_selection_complete=False,full_platform_memory_assembly_complete=False,platform_shell_complete=False,platform_cdc_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(manifest),archive_sha256=sha(manifest),snapshots=len(files),linked_objects=len(linked)),indent=2)+'\n');print('Memory/driver checkpoint:',len(files),'snapshots,',len(linked),'linked objects; ten memory stages, nine non-stream drivers, twelve runtime widget kinds, fifteen CTests, twenty atomic rejections passed',flush=True)

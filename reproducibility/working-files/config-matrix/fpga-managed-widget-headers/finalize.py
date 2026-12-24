from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-widget-headers';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();parent_path=r/'.local/config-matrix/fpga-managed-complete-banks/verification.json';parent=read(parent_path);archive=Path(parent['source_executable_archive']);assert parent['passed'] and sha(archive)==parent['source_executable_archive_sha256'];assert read(r/'.local/config-matrix/fpga-managed-complete-banks/archive-validation.json')['passed']
cmake=read(w/'cmake-build.json');first=read(w/'first-full-cmake-build.json');assert cmake['returncode']==first['returncode']==0 and cmake['unchanged_during_build'] and first['unchanged_during_build'] and cmake['protected_artifacts_preserved'] and first['protected_artifacts_preserved']
for name,digest in cmake['source_sha256'].items():assert sha(name)==digest,name
build=read(w/'official-build.json');run=read(w/'official-run.json');production=read(w/'drivers.json');assert run['returncode']==0 and run['binary_preserved'];assert production['passed'] and production['legacyABIBridgeKinds']==6 and production['atomicNegatives']==13 and not production['completeDriverRegistry'];assert sha(w/'header-probe')==run['binary_sha256']==build['binary_sha256']
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
for name,digest in build['object_sha256'].items():assert sha(name)==digest,name
for name,digest in run['input_sha256'].items():assert sha(name)==digest,name
parent_build_path=r/'.local/config-matrix/fpga-managed-complete-banks/build.json'
assert sha(parent_build_path)==parent['evidence_sha256'][str(parent_build_path)]
expected_objects=set(read(parent_build_path)['object_sha256'])
expected_objects.remove(str(r/'.local/config-matrix/fpga-managed-complete-banks/probe.o'))
expected_objects.update([str(w/'probe.o'),str(b/'CMakeFiles/goldengate-circt.dir/lib/Support/FPGAManagedWidgetHeaders.cpp.o')])
assert set(build['object_sha256'])==expected_objects

# Resolve parent inputs against immutable snapshots as well as their current
# files; older source epochs are not asserted equal to today's edited sources.
manifest=read(archive);snapshots={row['original']:row for row in manifest['files']}
for path in [run['command'][1],run['command'][2],run['command'][5]]:
 row=snapshots[path];assert sha(row['snapshot'])==row['sha256']==sha(path),path
abi=read(w/'runtime-abi-verification.json');assert abi['passed'] and sha(w/'runtime-abi.cpp')==abi['source_sha256'] and sha(w/'drivers.combined.h')==abi['header_sha256']
for name,digest in abi['runtime_header_sha256'].items():assert sha(name)==digest,name
ctests=read(w/'ctest-status.json');assert ctests['passed'] and ctests['completed']==ctests['expected']==7
for name,row in ctests['results'].items():
 assert row['returncode']==0 and row['binary_preserved'] and sha(b/('goldengate-'+name+'-test'))==row['binary_sha256'],name
 assert first['binary_sha256'][str(b/('goldengate-'+name+'-test'))]==row['binary_sha256'],name
 assert sha(w/(name+'-ctest.log'))==row['log_sha256'] and sha(w/(name+'-LastTest.log'))==row['last_test_sha256'],name
regression=read(w/'main-regression-verification.json');assert regression['passed'] and len(regression['byte_identical_products'])==11 and len(regression['path_only_products'])==1;assert sha(b/'goldengate-circt')==regression['compiler_sha256']
assert sha(r/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
log=(w/'official-run.log').read_text();assert 'LoadMem constructor memory config differs from the live platform interface' in log and 'PASS reject malformed-output:' in log and 'PASS reject late-clock-bank-ABI:' in log and 'PASS reject clock-mutation-6:' in log
paths=[p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h']]
paths += [Path(name) for name in cmake['source_sha256']]+[Path(name) for name in abi['runtime_header_sha256']]
paths += [Path(name) for name in run['input_sha256']]
paths += [w/'main-regression'/name for name in regression['current_products']]
paths += [w/'header-probe',b/'goldengate-circt']+[b/('goldengate-'+name+'-test') for name in ctests['results']]
paths += list((w/'before').iterdir())+[r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedWidgetHeadersTest.md']
epoch=w/'epochs'/sha(w/'header-probe');epoch.mkdir(parents=True,exist_ok=False);files=[]
for path in sorted(set(paths)):
 if not path.is_file():continue
 dest=epoch/'files'/path.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest);digest=sha(path);assert sha(dest)==digest
 files.append(dict(original=str(path),snapshot=str(dest),sha256=digest,bytes=path.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=build['object_sha256'],parent_archive=str(archive),parent_archive_sha256=sha(archive),native_source_sha256=cmake['source_sha256']),indent=2)+'\n')
proof=dict(passed=True,scope='Six allocated non-stream driver kinds on the actual twelve-bank instrumented Rocket U250+Print graph. Existing bridge ABI validators use independently Scala-validated FPGA addresses through actual complete Nasti/MCR/bank routes. No legacy wrapper or dispatcher is fabricated. LoadMem correctly retains the requirement for a live platform memory interface; complete driver registry and platform assembly remain pending.',driver_kinds=['SimulationMaster','ClockBridge','ResetPulse','UART','PeekPoke','BlockDev'],legacy_header_abi_preserved_with_fpga_addresses=True,actual_runtime_declarations_type_checked=True,legacy_header_ctests=7,atomic_negatives=13,input_ir_and_outputs_preserved=True,complete_mcr_definitions_regenerated=True,decoded_ground_fields_checked=True,retained_constructor_ownership_checked=True,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),development_compiler_sha256=sha(b/'goldengate-circt'),development_compiler_promoted=False,evidence_sha256={str(w/name):sha(w/name) for name in ['cmake-build.json','first-full-cmake-build.json','official-build.json','official-run.json','drivers.json','runtime-abi-verification.json','ctest-status.json','main-regression-verification.json']},loadmem_platform_dependency_enforced=True,remaining_memory_driver_integration=['LoadMem','TSI','FASED'],complete_driver_registry_complete=False,compiler_main_fpga_selection_complete=False,platform_memory_assembly_complete=False,platform_cdc_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(manifest),archive_sha256=sha(manifest),snapshots=len(files),linked_objects=len(build['object_sha256'])),indent=2)+'\n');print('Allocated widget-driver checkpoint:',len(files),'snapshots, six driver kinds, seven legacy suites, thirteen atomic rejections; memory/platform integration remains pending',flush=True)

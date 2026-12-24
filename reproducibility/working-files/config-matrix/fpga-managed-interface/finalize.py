from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-interface';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();parentpath=r/'.local/config-matrix/fpga-managed-shell/verification.json';parent=read(parentpath);archive=Path(parent['source_executable_archive']);assert parent['passed'] and sha(archive)==parent['source_executable_archive_sha256'];assert read(parentpath.parent/'archive-validation.json')['passed']
ancestors={};current=archive
while True:
 data=read(current)
 for row in data['files']:ancestors.setdefault(row['original'],row)
 if not data.get('parent_archive'):break
 nextPath=Path(data['parent_archive']);assert sha(nextPath)==data['parent_archive_sha256'];current=nextPath
cmake=read(w/'cmake-build.json');assert cmake['returncode']==0 and cmake['unchanged_during_build'] and cmake['protected_artifacts_preserved']
for p,h in cmake['source_sha256'].items():assert sha(p)==h,p
for p,h in cmake['binary_sha256'].items():assert sha(p)==h,p
base=set(read(parentpath.parent/'official-runs.json')['shell']['object_sha256']);base.remove(str(parentpath.parent/'shell-official.o'));base.add(str(b/'CMakeFiles/goldengate-circt.dir/lib/Support/FPGAManagedInterfaceHeader.cpp.o'));linked={};paths=[]
for mode in ['control25','vitis']:
 build=read(w/(mode+'-official-build.json'));run=read(w/(mode+'-official-run.json'));assert run['returncode']==0 and run['binary_preserved'] and sha(run['command'][0])==run['binary_sha256']==build['binary_sha256']
 for key in ['source_sha256','object_sha256']:
  for p,h in build[key].items():assert sha(p)==h,p
 objects=set(build['object_sha256']);objects.remove(str(w/(mode+'.o')));assert objects==base,mode
 linked.update(build['object_sha256']);paths += [Path(run['command'][0])]
 for p,h in run['input_sha256'].items():
  row=ancestors[p];assert sha(p)==h==row['sha256']==sha(row['snapshot']),p;paths.append(Path(p))
 proof=read(w/('official-'+mode+'.json'));assert proof['passed'] and proof['interfaceCases']==3 and proof['atomicNegatives']==19 and proof['runtimeWidgetKinds']==12 and not proof['fullPlatformComplete']
 for channels in [1,2,4]:
  directory=w/('official-'+mode+'-'+str(channels));paths += [p for p in directory.iterdir() if p.is_file()]
abi=read(w/'official-runtime-verification.json');assert abi['passed'] and abi['case_count']==6 and abi['widget_kinds']==12
for case in abi['cases']:
 directory=Path(case['case']);assert case['driver_fragments_byte_identical_to_parent'] and sha(directory/'runtime-config')==case['config_binary_sha256']
 for key in ['header_sha256','source_sha256']:
  for p,h in case[key].items():assert sha(p)==h,p
for p,h in abi['runtime_header_sha256'].items():assert sha(p)==h,p;paths.append(Path(p))
ctests=read(w/'ctest-status.json');assert ctests['passed'] and ctests['completed']==ctests['expected']==16
for name,row in ctests['results'].items():
 binaryName='fased-header' if name in ['fased-multi-header','fased-multi-ddr-header'] else name;binary=b/('goldengate-'+binaryName+'-test');assert row['returncode']==0 and row['binary_preserved'] and sha(binary)==row['binary_sha256'];assert cmake['binary_sha256'][str(binary)]==row['binary_sha256']
 assert sha(w/(name+'-ctest.log'))==row['log_sha256'] and sha(w/(name+'-LastTest.log'))==row['last_test_sha256']
regression=read(w/'main-regression-verification.json');assert regression['passed'] and len(regression['byte_identical_products'])==11 and len(regression['path_only_products'])==1 and sha(b/'goldengate-circt')==regression['compiler_sha256']
assert sha(r/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
paths += [p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h','.vh']]
paths += [Path(p) for p in cmake['source_sha256']]+[Path(p) for p in cmake['binary_sha256']]
paths += [w/'main-regression'/name for name in regression['current_products']]
paths += list((w/'before').iterdir())+[r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedInterfaceHeaderTest.md']
epoch=w/'epochs'/sha(w/'interface-control25-official-probe');epoch.mkdir(parents=True,exist_ok=False);files=[]
for p in sorted(set(paths)):
 if not p.is_file():continue
 relative=p.relative_to(r) if p.is_relative_to(r) else Path('__external__')/p.relative_to('/')
 dest=epoch/'files'/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);digest=sha(p);assert sha(dest)==digest;files.append(dict(original=str(p),snapshot=str(dest),sha256=digest,bytes=p.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=linked,parent_archive=str(archive),parent_archive_sha256=sha(archive),native_source_sha256=cmake['source_sha256']),indent=2)+'\n')
proof=dict(passed=True,scope='Read-only ordinary FPGA-managed C++/Verilog/partition interface fragments derived by private assembly and verification of the actual native shell. Six selected Rocket U250+Print-derived graphs cover control25/id12 and Vitis12/id1 geometry with1/2/4 physical memory ports. Full shim/CDC, output publication and compiler Main selection remain separate.',actual_cmake_main_implementations=True,interface_cases=6,physical_memory_channel_cases=[1,2,4],connected_memory_channels=1,control_geometries=[dict(address_bits=25,id_bits=12),dict(address_bits=12,id_bits=1)],fpga_dma_geometry=dict(address_bits=22,id_bits=4,data_bits=512),atomic_negatives=38,caller_ir_and_all_output_strings_preserved=True,private_shell_complete_hardware_validation=True,all_runtime_widget_kinds=12,actual_runtime_configurations_executed=6,compile_time_runtime_geometry_checks=True,escaped_target_names_verified=True,verilog_macros_exactly_verified=True,driver_fragments_byte_identical_to_parent=True,shared_legacy_formatter_preserved=True,legacy_ctest_suites=16,main_regression_byte_identical_products=11,main_regression_path_only_products=1,development_compiler_sha256=sha(b/'goldengate-circt'),development_compiler_promoted=False,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),evidence_sha256={str(w/name):sha(w/name) for name in ['cmake-build.json','control25-official-build.json','control25-official-run.json','vitis-official-build.json','vitis-official-run.json','official-control25.json','official-vitis.json','official-runtime-verification.json','ctest-status.json','main-regression-verification.json']},metasim_interface_fragments_complete_for_verified_cases=True,output_annotation_publication_complete=False,physical_platform_shim_complete=False,platform_cdc_complete=False,compiler_main_fpga_selection_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(manifest),archive_sha256=sha(manifest),snapshots=len(files),linked_objects=len(linked)),indent=2)+'\n');print('FPGA interface checkpoint:',len(files),'snapshots,',len(linked),'linked objects; six interface/SDK cases,38 atomic rejections,16 legacy suites; physical shim/CDC, publication and Main selection remain pending',flush=True)

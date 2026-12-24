from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();parentpath=r/'.local/config-matrix/fpga-managed-memory/verification.json';parent=read(parentpath);archive=Path(parent['source_executable_archive']);assert parent['passed'] and sha(archive)==parent['source_executable_archive_sha256'];assert read(parentpath.parent/'archive-validation.json')['passed']
# Ancestor evidence is resolved against immutable snapshots, not current sources.
ancestors={};current=archive
while True:
 data=read(current)
 for row in data['files']:ancestors.setdefault(row['original'],row)
 if not data.get('parent_archive'):break
 nextPath=Path(data['parent_archive']);assert sha(nextPath)==data['parent_archive_sha256'];current=nextPath
cmake=read(w/'cmake-build.json');assert cmake['returncode']==0 and cmake['unchanged_during_build'] and cmake['protected_artifacts_preserved']
for p,h in cmake['source_sha256'].items():assert sha(p)==h,p
for p,h in cmake['binary_sha256'].items():assert sha(p)==h,p
runs=read(w/'official-runs.json');assert set(runs)=={'shell','vitis-banks','vitis-memory','vitis-shell','vitis-streams'};linked={};paths=[]
baseObjects=set(read(parentpath.parent/'production-official-build.json')['object_sha256']);baseObjects.remove(str(parentpath.parent/'production.o'));baseObjects.add(str(b/'CMakeFiles/goldengate-circt.dir/lib/Transforms/FPGAManagedTopShell.cpp.o'))
for mode,run in runs.items():
 assert run['returncode']==0 and run['binary_preserved'] and sha(run['command'][0])==run['binary_sha256'],mode
 for key in ['source_sha256','object_sha256','input_sha256']:
  for p,h in run[key].items():assert sha(p)==h,p
 objects=set(run['object_sha256']);objects.remove(str(w/(mode+'-official.o')));assert objects==baseObjects,mode
 linked.update(run['object_sha256']);paths += [Path(run['command'][0])]+list(map(Path,run['input_sha256']))
for name in ['official-shell','official-vitis-shell']:
 proof=read(w/(name+'.json'));assert proof['passed'] and proof['physicalChannelCases']==3 and proof['atomicNegatives']==16 and not proof['fullPlatformComplete']
for mode in ['shell','vitis-shell']:
 log=(w/(mode+'-official-run.log')).read_text();assert '1525 old modules preserved' in log and 'PASS reject mutation-10:' in log
for path in runs['shell']['input_sha256']:
 row=ancestors[path];assert sha(row['snapshot'])==row['sha256']==sha(path),path
for path in runs['vitis-banks']['input_sha256']:
 row=ancestors[path];assert sha(row['snapshot'])==row['sha256']==sha(path),path
p=read(w/'official-vitis-banks.json');assert p['passed'] and p['boundWidgets']==12 and p['unboundWidgets']==0 and p['constructorsPreserved']==9
p=read(w/'official-vitis-memory.json');assert p['passed'] and p['controlBindingComplete'] and p['constructorsPreserved']==9 and p['originalModulesPreserved']==1499
pairs=[(w/'official-vitis-banks.engine.const.h',r/'.local/config-matrix/fpga-managed-complete-banks/production.engine.const.h'),(w/'official-vitis-memory.drivers.h',parentpath.parent/'drivers.combined.h'),(w/'official-vitis-streams.print.const.h',parentpath.parent/'streams.print.const.h'),(w/'official-vitis-streams.trace.const.h',parentpath.parent/'streams.trace.const.h'),(w/'official-vitis-streams.decoders.h',parentpath.parent/'streams.decoders.h')]
for a,other in pairs:assert a.read_bytes()==other.read_bytes(),a
abi=read(w/'runtime-all-abi-verification.json');assert abi['passed'] and abi['widget_kinds']==12 and sha(w/'runtime-all-abi.cpp')==abi['source_sha256'] and sha(w/'drivers.all.h')==abi['header_sha256']
for key in ['input_sha256','runtime_header_sha256']:
 for p,h in abi[key].items():assert sha(p)==h,p;paths.append(Path(p))
selection=read(w/'stream-selection-verification.json');assert selection['passed'] and selection['cases_per_source']==7
selectionBuild=read(w/'stream-selection-build.json');assert sha(w/'stream-selection-build.json')==selection['build_sha256']
for row in selectionBuild['results'].values():
 for key in ['source_sha256','class_sha256']:
  for p,h in row[key].items():assert sha(p)==h,p;paths.append(Path(p))
for p,h in selection['output_sha256'].items():assert sha(p)==h,p
classpath=read(w/'stream-selection-classpath.json');assert classpath['verified_upstream_git_blobs']
for p,h in classpath['classpath_sha256'].items():assert sha(p)==h,p;paths.append(Path(p))
ctest=read(w/'ctest-status.json');assert ctest['passed'] and ctest['completed']==ctest['expected']==2 and ctest['compiler_preserved'] and sha(b/'goldengate-circt')==ctest['compiler_sha256']
for name,row in ctest['results'].items():
 p=b/('goldengate-'+name+'-test');assert row['returncode']==0 and row['binary_preserved'] and sha(p)==row['binary_sha256'];paths.append(p)
 assert sha(w/(name+'-ctest.log'))==row['log_sha256'] and sha(w/(name+'-LastTest.log'))==row['last_test_sha256']
regression=read(w/'main-regression-verification.json');assert regression['passed'] and len(regression['byte_identical_products'])==11 and len(regression['path_only_products'])==1 and sha(b/'goldengate-circt')==regression['compiler_sha256']
assert sha(r/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
paths += [p for p in w.iterdir() if p.is_file() and p.suffix in ['.py','.cpp','.json','.log','.h','.mlir']]
paths += [Path(p) for p in cmake['source_sha256']]+[Path(p) for p in cmake['binary_sha256']]
paths += [w/'main-regression'/name for name in regression['current_products']]
paths += list((w/'before').iterdir())+[r/'sims/firesim/sim/goldengate-circt/test/Transforms/FPGAManagedTopShellTest.md',r/'automation/config_matrix/reference/FPGATopStreamSelectionReference.scala',r/'.local/config-matrix/upstream-fpga-streams/provenance.json']
# Preserve the initial successful source epoch and the exact collision-fix delta.
paths += [p for p in (w/'before-ext-symbol-fix').iterdir() if p.is_file()]
epoch=w/'epochs'/sha(w/'shell-official-probe');epoch.mkdir(parents=True,exist_ok=False);files=[]
for p in sorted(set(paths)):
 if not p.is_file():continue
 relative=p.relative_to(r) if p.is_relative_to(r) else Path('__external__')/p.relative_to('/')
 dest=epoch/'files'/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);digest=sha(p);assert sha(dest)==digest;files.append(dict(original=str(p),snapshot=str(dest),sha256=digest,bytes=p.stat().st_size))
manifest=epoch/'manifest.json';manifest.write_text(json.dumps(dict(files=files,linked_objects=linked,parent_archive=str(archive),parent_archive_sha256=sha(archive),native_source_sha256=cmake['source_sha256']),indent=2)+'\n')
proof=dict(passed=True,scope='Ordinary outgoing FPGA-managed platform-independent FPGATop shell on the actual twelve-bank Rocket U250+Print-derived graph and a second native graph using Vitis12/1 control and22/4/512 DMA geometry. This is not a physical Vitis shim/CDC or a compiler Main platform selection.',actual_cmake_main_implementations=True,source_selection_cases=14,source_revision='9db588176c19e7252ed3027b2028bc21095f863a',shell_control_geometries=[dict(address_bits=25,id_bits=12),dict(address_bits=12,id_bits=1)],physical_memory_channel_cases=[1,2,4],connected_memory_channels=1,shell_cases=6,atomic_negatives=32,preexisting_module_definitions_preserved=1525,literal_annotations_preserved=True,canonical_stream_fabric_regenerated=True,canonical_memory_interface_regenerated=True,external_module_symbol_collision_fixed=True,vitis_geometry_nonstream_drivers=9,combined_runtime_widget_kinds=12,driver_fragments_byte_identical_to_parent=True,legacy_ctest_suites=2,main_regression_byte_identical_products=11,main_regression_path_only_products=1,development_compiler_sha256=sha(b/'goldengate-circt'),development_compiler_promoted=False,source_executable_archive=str(manifest),source_executable_archive_sha256=sha(manifest),evidence_sha256={str(w/name):sha(w/name) for name in ['cmake-build.json','official-runs.json','official-shell.json','official-vitis-banks.json','official-vitis-memory.json','official-vitis-shell.json','runtime-all-abi-verification.json','stream-selection-build.json','stream-selection-verification.json','stream-selection-classpath.json','ctest-status.json','main-regression-verification.json']},platform_independent_shell_complete_for_verified_cases=True,physical_platform_shim_complete=False,platform_cdc_complete=False,metasim_interface_header_complete=False,compiler_main_fpga_selection_complete=False,vitis_whole_compile_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(manifest),archive_sha256=sha(manifest),snapshots=len(files),linked_objects=len(linked)),indent=2)+'\n');print('Ordinary FPGA shell checkpoint:',len(files),'snapshots,',len(linked),'linked objects; six shell cases,32 atomic rejections,14 Scala selection cases; physical shim/CDC, interface header and Main integration remain pending',flush=True)

from pathlib import Path
import json,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';b=r/'.local/goldengate-circt-tests';source=r/'sims/firesim/sim/goldengate-circt'
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=read(w/'cmake-build.json');assert not build['returncode'] and build['unchanged_during_build'] and build['protected_preserved']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
for p,h in build['binary_sha256'].items():assert sha(p)==h,p
for p,h in build['protected_sha256'].items():assert sha(p)==h,p
mainbuild=read(w/'initial-reference-parser-convention/cmake-build.json');assert not mainbuild['returncode'] and mainbuild['unchanged_during_build']
assert mainbuild['binary_sha256'][str(b/'goldengate-circt')]==sha(b/'goldengate-circt')
changed=[p for p,h in mainbuild['source_sha256'].items() if sha(p)!=h]
assert changed==[str(source/'test/Transforms/VitisShimTest.cpp')],changed
official=read(w/'official-run.json');emit=read(w/'emit-run.json');linked={}
for proof in [official,emit]:
 assert proof['returncode']==0 and proof['binary_preserved'] and sha(proof['command'][0])==proof['binary_sha256']
 for p,h in proof['object_sha256'].items():assert sha(p)==h,p;linked[p]=h
for p,h in official['input_sha256'].items():assert sha(p)==h,p
assert emit['input_preserved'] and sha(emit['command'][1])==emit['input_sha256'] and sha(emit['command'][2])==emit['output_sha256']
objects=set(official['object_sha256']);old=set(read(r/'.local/config-matrix/fpga-managed-interface/control25-official-build.json')['object_sha256']);old.remove(str(r/'.local/config-matrix/fpga-managed-interface/control25.o'))
assert objects==old|{str(b/'CMakeFiles/goldengate-circt.dir/lib/Transforms/VitisShim.cpp.o'),str(b/'CMakeFiles/goldengate-vitis-shim-test.dir/test/Transforms/VitisShimTest.cpp.o')}
mainObject=b/'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';linked[str(mainObject)]=sha(mainObject)
run=read(w/'official/run.json');assert run['passed'] and run['sourceCases']==4 and run['atomicNegatives']==140 and run['pinComparisons']==1036288 and run['productionModulesPreserved']==1526 and not run['wholePlatformComplete']
ctest=read(w/'ctest-status.json');assert ctest['passed'] and ctest['completed']==ctest['expected']==4
for name,row in ctest['results'].items():
 assert row['returncode']==0 and row['binary_preserved'] and sha(b/('goldengate-'+name+'-test'))==row['binary_sha256']
regression=read(w/'main-regression-verification.json');assert regression['passed'] and len(regression['byte_identical_products'])==11 and len(regression['path_only_products'])==1 and regression['compiler_sha256']==sha(b/'goldengate-circt')
rtl=read(w/'rtl-verification.json');assert rtl['passed'] and sha(w/'official/production.sv')==rtl['native_rtl_sha256'] and len(rtl['top_ports'])==58 and sum(map(len,rtl['vendor_pin_names'].values()))==127
reference=read(w/'reference-build.json');assert reference['passed']
for p,h in reference['compile']['source_sha256'].items():assert sha(p)==h,p
for p,h in reference['class_sha256'].items():assert sha(p)==h,p
for label,row in reference['runs'].items():
 assert row['returncode']==0 and all(row[k] for k in ['emitted_shim_module_verified','mmcm_instance_verified','control_cdc_instance_verified','memory_cdc_instance_verified'])
 for p,h in row['products'].items():assert sha(p)==h,p
fixtures=read(source/'test/Inputs/VitisShim/provenance.json')
for label,row in fixtures['cases'].items():
 for name,h in row['captured_inputs'].items():assert sha(source/'test/Inputs/VitisShim'/name)==h,name
 for p in (source/'test/Inputs/VitisShim').glob(label+'.*'):
  if p.suffix not in ['.fir','.json']:assert p.read_bytes()==(w/'official'/p.name).read_bytes(),p
parent=read(r/'.local/config-matrix/fpga-managed-interface/verification.json');archive=Path(parent['source_executable_archive']);assert parent['passed'] and sha(archive)==parent['source_executable_archive_sha256']
ancestors={};current=archive
while True:
 data=read(current)
 for row in data['files']:ancestors.setdefault(row['original'],row)
 if not data.get('parent_archive'):break
 current=Path(data['parent_archive']);assert sha(current)==data['parent_archive_sha256']
for p,h in official['input_sha256'].items():
 row=ancestors[p];assert row['sha256']==h==sha(row['snapshot'])
classpath={}
for item in reference['compile']['runtime_classpath'].split(':'):
 p=Path(item)
 for q in ([p] if p.is_file() else sorted(p.rglob('*'))):
  if q.is_file():classpath[str(q)]=sha(q)
(w/'reference-classpath.json').write_text(json.dumps(classpath,indent=2)+'\n')
paths=[Path(p) for p in build['source_sha256']]+[Path(p) for p in linked]+[Path(p) for p in build['binary_sha256']]
paths += [b/('goldengate-'+name+'-test') for name in ctest['results']]
paths += [Path(p) for p in official['input_sha256']]+[Path(official['command'][0]),Path(emit['command'][0])]
paths += [Path(p) for p in reference['compile']['source_sha256']]+[Path(p) for p in reference['class_sha256']]
paths += [p for p in w.rglob('*') if p.is_file() and 'epochs' not in p.parts and 'main-regression' not in p.parts and p.suffix not in ['.o','.d']]
paths += [w/'main-regression'/name for name in regression['current_products']]
paths += [source/'test/Support/VitisShimTest.md']
epoch=w/'epochs'/sha(official['command'][0]);epoch.mkdir(parents=True,exist_ok=False);files=[]
for p in sorted(set(paths)):
 if not p.is_file():continue
 relative=p.relative_to(r) if p.is_relative_to(r) else Path('__external__')/p.relative_to('/')
 dest=epoch/'files'/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);h=sha(p);assert sha(dest)==h
 files.append({'original':str(p),'snapshot':str(dest),'sha256':h,'bytes':p.stat().st_size})
manifest=epoch/'manifest.json';manifest.write_text(json.dumps({'files':files,'linked_objects':linked,'native_source_sha256':build['source_sha256'],'parent_archive':str(archive),'parent_archive_sha256':sha(archive)},indent=2)+'\n')
proof={'passed':True,'scope':'Physical Vitis shim assembly and actual simulator RTL emission on the complete native Rocket+Print graph. Four independently driven Scala source boundary cases cover optional DRAM and outgoing FPGA streams. Driver/interface publication and compiler Main selection remain separate.','source_cases':4,'pin_comparisons':run['pinComparisons'],'atomic_negatives':140,'production_module_bodies_preserved':1526,'actual_cmake_main_implementations':True,'vendor_schema_parameter_convention_exact':True,'ipgen_and_platform_collateral_exact':True,'actual_production_rtl_emitted':True,'production_rtl_bytes':rtl['native_bytes'],'physical_top_pins':58,'vendor_instance_pins':127,'ctest_suites':4,'main_regression_byte_identical_products':11,'main_regression_path_only_products':1,'development_compiler_sha256':sha(b/'goldengate-circt'),'development_compiler_promoted':False,'physical_shim_complete_for_verified_source_cases':True,'cdc_wiring_matches_source':True,'vendor_internal_cdc_behavior_simulated':False,'output_annotation_publication_complete':False,'compiler_main_fpga_selection_complete':False,'vitis_whole_compile_supported':False,'full_matrix_complete':False,'source_executable_archive':str(manifest),'source_executable_archive_sha256':sha(manifest),'evidence_sha256':{str(w/name):sha(w/name) for name in ['reference-build.json','reference-classpath.json','boundary-cuts.json','cmake-build.json','ctest-status.json','official-run.json','official/run.json','emit-run.json','rtl-verification.json','main-regression-verification.json']},'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n')
for row in files:assert sha(row['snapshot'])==row['sha256']
(w/'archive-validation.json').write_text(json.dumps({'passed':True,'archive':str(manifest),'archive_sha256':sha(manifest),'snapshots':len(files),'linked_objects':len(linked),'source_classpath_entries':len(classpath)},indent=2)+'\n')
print('Vitis physical checkpoint:',len(files),'snapshots,',len(linked),'linked objects;',run['pinComparisons'],'pin comparisons; actual25MB RTL; Main integration remains pending',flush=True)

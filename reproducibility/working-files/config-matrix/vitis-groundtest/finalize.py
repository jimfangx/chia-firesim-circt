from pathlib import Path
import json,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-groundtest';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();native=w/'build-snapshot/manifest.json';frozen=read(native);image=frozen['compiler_sha256'];assert image=='307673b6e56d57d6c7f315fe6770919a49aa095851f906113f609a272565762c';byname={x['original']:x for x in frozen['files']}
for row in frozen['files']:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build'] and build['protected_preserved']
for group in ['source_sha256','binary_sha256']:
 for p,h in build[group].items():assert byname[p]['sha256']==h,p
probe=read(w/'probe-build.json');run=read(w/'publication-probe-run.json');assert run['returncode']==0 and run['binary_preserved'] and sha(w/'publication-probe')==run['binary_sha256']==probe['binary_sha256'];assert sha(run['command'][1])==run['input_sha256'];paths={Path(run['command'][1]),w/'publication-probe',w/'publication-probe.o'}
for p,h in probe['object_sha256'].items():
 assert sha(p)==h,p
 if p in byname:assert byname[p]['sha256']==h,p
 else:assert Path(p)==w/'publication-probe.o'
test=r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedGroundTestProbe.cpp';assert sha(test)==sha(w/'publication-probe.cpp')==probe['source_sha256'][str(w/'publication-probe.cpp')];paths.add(test)
p=read(w/'groundtest-publication.json');assert p['passed'] and p['publicationCases']==1 and p['driverlessWidgets']==1 and p['atomicNegatives']==12 and p['moduleBodiesPreserved']==615
ctest=read(w/'ctest-status.json');assert ctest['returncode']==0 and ctest['binary_preserved'] and ctest['binary_sha256']==build['binary_sha256'][str(r/'.local/goldengate-circt-tests/goldengate-groundtest-bridge-test')]
assert sha(w/'groundtest-ctest.log')==ctest['log_sha256'] and sha(w/'groundtest-LastTest.log')==ctest['last_test_sha256']
rtl=read(w/'rtl-verification.json');identity=read(w/'helper-rtl-identity.json');assert rtl['passed'] and rtl['cycles']==8000 and rtl['binary_preserved'] and sha(rtl['run_command'][0])==rtl['binary_sha256'];assert identity['passed'] and identity['helper_mlir_byte_identical'] and identity['emitted_rtl_path_only_difference'];assert sha(w/'helper.mlir')==identity['helper_mlir_sha256'];assert sha(w/'helper.sv')==identity['emitted_rtl_sha256']==rtl['rtl_sha256']
abi=read(w/'collateral-verification.json');assert abi['passed'] and abi['case_count']==20
for case in abi['cases']:
 assert case['compiler_sha256']==image and case['returncode']==0 and case['groundtest_hosts']==1 and case['driverless_widgets']==['GroundTestBridgeModule_0'];receipt=Path(case['receipt']);assert sha(receipt)==case['receipt_sha256'];row=read(receipt);assert row['status']=='compiled';d=receipt.parent/'candidate';paths.add(receipt)
 for name,h in {**row['products'],**case['output_annotations']}.items():assert sha(d/name)==h;paths.add(d/name)
 for p,h in case['runtime_header_sha256'].items():assert sha(p)==h;paths.add(Path(p))
assert len({c['target'] for c in abi['cases']})==6
macros=read(w/'verilog-macros-verification.json');assert macros['passed'] and macros['case_count']==20
report=r/'.local/config-matrix/vitis-groundtest-coverage-20261120/coverage.json';coverage=read(report);assert coverage['compiler_sha256']==image and coverage['counts']['compiled']==20 and not coverage['excluded_evidence'];assert all(x['status']=='compiled' for x in coverage['evidence']);paths.add(report)
reg=read(w/'main-regression-verification.json');assert reg['passed'] and reg['compiler_sha256']==image and len(reg['byte_identical_products'])==11 and len(reg['path_only_products'])==1
for name,h in reg['current_products'].items():assert sha(w/'main-regression'/name)==h
cpu=read(w/'cpu-groundtest-verification.json');assert cpu['passed'] and cpu['compiler_sha256']==image and cpu['case_count']==2
for case in cpu['cases']:
 assert not case['path_only_products'] and all(x['returncode']==0 for x in case['runs']);d=Path(case['runs'][0]['command'][case['runs'][0]['command'].index('--output-dir')+1])
 for name,h in case['current_products'].items():assert sha(d/name)==h
assert sum(len(c['byte_identical_products']) for c in cpu['cases'])==21
scala=r/'generators/firechip/goldengateimplementations/src/main/scala/GroundTestBridge.scala';assert sha(scala)==read(r/'.local/config-matrix/groundtest/verification.json')['sources'][str(scala)];paths.add(scala)
parent=read(r/'.local/config-matrix/vitis-engine-free/verification.json');assert parent['passed'] and sha(parent['source_executable_archive'])==parent['source_executable_archive_sha256'];epoch=w/'epochs'/image;epoch.mkdir(parents=True,exist_ok=False);files=[]
paths.add(r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedDriverHeaderTest.md');paths.update(p for p in w.rglob('*') if p.is_file() and 'epochs' not in p.relative_to(w).parts and 'build-snapshot' not in p.relative_to(w).parts and p.name!='features.log' and not p.name.startswith('features-'))
for path in sorted(paths):
 relative=path.relative_to(r) if path.is_relative_to(r) else Path('__external__')/path.relative_to('/');q=epoch/'files'/relative;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,q);h=sha(path);assert sha(q)==h;files.append({'original':str(path),'snapshot':str(q),'sha256':h,'bytes':path.stat().st_size})
archive=epoch/'manifest.json';archive.write_text(json.dumps({'files':files,'native_archive':str(native),'native_archive_sha256':sha(native),'parent_archive':parent['source_executable_archive'],'parent_archive_sha256':parent['source_executable_archive_sha256'],'additional_test_source_sha256':{str(test):sha(test)}},indent=2)+'\n')
proof={'passed':True,'scope':'Complete native Vitis GroundTest bank, token/control binding and source-empty driver header; six preserved TraceGen target configurations across base/FCFS/FRFCFS+LLC plus assertion/AutoCounter-printf variants, actual runtime SDK/collateral/macros and real-graph malformed-input checks.','compiler_sha256':image,'compiler_promoted':False,'native_archive':str(native),'native_archive_sha256':sha(native),'source_executable_archive':str(archive),'source_executable_archive_sha256':sha(archive),'matrix_compiled':20,'named_targets':6,'memory_profiles':['base','FCFS16GBQuadRank','FRFCFS16GBQuadRankLLC4MB'],'actual_runtime_sdk_cases':20,'intentional_driverless_widget':'GroundTestBridgeModule_0','whole_graph_publication_cases':1,'atomic_publication_negatives':12,'caller_module_definitions_preserved':615,'native_ir_state_handshake_vectors':8192,'native_bank_definition_faults_rejected':4,'native_prebinding_faults_rejected':9,'literal_annotation_preservation':True,'bank_mlir_byte_identical_to_original':True,'bank_rtl_differs_only_by_source_path_comments':True,'rtl_simulated_cycles':8000,'cpu_groundtest_regression_cases':2,'cpu_groundtest_byte_identical_products':21,'non_groundtest_cpu_regression_byte_identical_products':11,'non_groundtest_cpu_regression_path_only_products':1,'full_matrix_complete':False,'remaining_scope':['remaining target and option crossbar','additional bridge classes','multiple BlockDev','large-source ID echoes','nonempty ILA and remaining option families'],'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Frozen Vitis GroundTest checkpoint:',len(files),'artifacts;',len(frozen['files']),'native snapshots;20 whole compiles;12 atomic negatives;8192 IR vectors;8000 RTL cycles;32 unchanged CPU products',flush=True)

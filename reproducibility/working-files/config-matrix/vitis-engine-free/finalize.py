from pathlib import Path
import json,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-engine-free';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();native=w/'build-snapshot/manifest.json';frozen=read(native);image=frozen['compiler_sha256'];assert image=='b08953734684903cb0cac33bbcb0ffb044de6dc69c3debfc0da03152fd33d581';byname={x['original']:x for x in frozen['files']}
for x in frozen['files']:assert sha(x['snapshot'])==x['sha256'],x['snapshot']
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build'] and build['protected_preserved']
for group in ['source_sha256','binary_sha256']:
 for p,h in build[group].items():assert byname[p]['sha256']==h,p
probe=read(w/'probe-build.json');assert sha(w/'publication-probe')==probe['binary_sha256'];paths={w/'publication-probe',w/'publication-probe.o'}
for p,h in probe['object_sha256'].items():
 assert sha(p)==h,p
 if p in byname:assert byname[p]['sha256']==h,p
 else:assert Path(p)==w/'publication-probe.o'
source=r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedEngineFreeProbe.cpp';assert sha(source)==sha(w/'publication-probe.cpp')==probe['source_sha256'][str(w/'publication-probe.cpp')];paths.add(source)
for name in ['publication-probe-run.json','csv-publication-probe-run.json']:
 run=read(w/name);assert run['returncode']==0 and run['binary_preserved'] and run['binary_sha256']==probe['binary_sha256'];assert sha(run['command'][1])==run['input_sha256'];paths.add(Path(run['command'][1]))
for name,hosts,negatives in [('engine-free-publication',0,7),('csv-engine-free-publication',2,19)]:
 p=read(w/(name+'.json'));assert p['passed'] and p['publicationCases']==6 and p['instrumentationHosts']==hosts and p['atomicNegatives']==negatives and p['moduleBodiesPreserved']==1499
 p=read(w/(name+'-runtime.json'));assert p['passed'] and p['case_count']==6
 for case in p['cases']:
  assert case['returncode']==0 and sha(case['header'])==case['header_sha256']
  for path,h in case['runtime_header_sha256'].items():assert sha(path)==h;paths.add(Path(path))
proofs=[read(w/'collateral-verification.json'),read(w/'no-memory-collateral/collateral-verification.json')];assert [p['case_count'] for p in proofs]==[7,4];cases=sum([p['cases'] for p in proofs],[])
for p in proofs:assert p['passed']
for case in cases:
 assert case['compiler_sha256']==image and case['returncode']==0;receipt=Path(case['receipt']);assert sha(receipt)==case['receipt_sha256'];row=read(receipt);assert row['status']=='compiled';d=receipt.parent/'candidate';paths.add(receipt)
 for n,h in {**row['products'],**case['output_annotations']}.items():assert sha(d/n)==h,n;paths.add(d/n)
 for p,h in case['runtime_header_sha256'].items():assert sha(p)==h;paths.add(Path(p))
macro=read(w/'verilog-macros-verification.json');assert macro['passed'] and macro['case_count']==11 and macro['all_four_memory_stream_selections'];assert sum(not c['stream_engine_present'] for c in macro['cases'])==8
report=r/'.local/config-matrix/vitis-engine-free-coverage-20261120/coverage.json';coverage=read(report);assert coverage['compiler_sha256']==image and coverage['counts']['compiled']==11 and not coverage['excluded_evidence'];assert all(x['status']=='compiled' for x in coverage['evidence']);paths.add(report);paths.add(Path(coverage['inventory']))
red=read(w/'before-run.json');assert red['returncode']==1 and red['compiler_preserved']
for p in (r/'.local/config-matrix/vitis-engine-free-before-20261120/rows').glob('*/result.json'):
 row=read(p);assert row['status']=='compile_failed' and 'without outgoing streams requires the engine-free' in row['stderr_tail'];paths.add(p)
reg=read(w/'main-regression-verification.json');assert reg['passed'] and reg['compiler_sha256']==image and len(reg['byte_identical_products'])==11 and len(reg['path_only_products'])==1
for name,h in reg['current_products'].items():assert sha(w/'main-regression'/name)==h
stream=read(w/'stream-regression-verification.json');assert stream['passed'] and stream['compiler_sha256']==image and len(stream['cases'])==2
for case in stream['cases']:
 assert case['returncode']==0 and len(case['byte_identical_products'])==14 and len(case['path_only_products'])==1
 d=Path(case['command'][case['command'].index('--output-dir')+1])
 for name,h in case['current_products'].items():assert sha(d/name)==h
selection=r/'.local/config-matrix/fpga-managed-shell/selection-upstream.json';empty=next(p for p in read(selection) if p['case']=='empty');assert empty=={'case':'empty','ordinary_engine_present':False,'peer_engine_present':False,'cpu_node_present':False,'fpga_node':None};paths.add(selection)
# Physical shim implementation and test executable are unchanged from the
# previously executed four Scala-reference boundary cases.
ctest=read(r/'.local/config-matrix/vitis-instrumentation/ctest-status.json')['results']['vitis-shim'];binary=r/'.local/goldengate-circt-tests/goldengate-vitis-shim-test';assert sha(binary)==ctest['binary_sha256']==build['binary_sha256'][str(binary)] and ctest['returncode']==0 and ctest['binary_preserved']
for suffix,key in [('-ctest.log','log_sha256'),('-LastTest.log','last_test_sha256')]:p=r/'.local/config-matrix/vitis-instrumentation'/('vitis-shim'+suffix);assert sha(p)==ctest[key];paths.add(p)
parent=read(r/'.local/config-matrix/vitis-instrumentation-v2-focus/verification.json');assert parent['passed'] and sha(parent['source_executable_archive'])==parent['source_executable_archive_sha256'];epoch=w/'epochs'/image;epoch.mkdir(parents=True,exist_ok=False)
paths.add(r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedDriverHeaderTest.md')
paths.update(p for p in w.rglob('*') if p.is_file() and 'epochs' not in p.relative_to(w).parts and 'build-snapshot' not in p.relative_to(w).parts and p.name!='baseline.log' and p.name!='baseline-run.json' and p.suffix in ['.json','.log','.cpp','.py','.h','.vh','.tcl','.d','.sv','.v','.o'])
files=[]
for p in sorted(paths):
 relative=p.relative_to(r) if p.is_relative_to(r) else Path('__external__')/p.relative_to('/');q=epoch/'files'/relative;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q);h=sha(p);assert sha(q)==h;files.append({'original':str(p),'snapshot':str(q),'sha256':h,'bytes':p.stat().st_size})
archive=epoch/'manifest.json';archive.write_text(json.dumps({'files':files,'native_archive':str(native),'native_archive_sha256':sha(native),'parent_archive':parent['source_executable_archive'],'parent_archive_sha256':parent['source_executable_archive_sha256'],'additional_test_source_sha256':{str(source):sha(source)}},indent=2)+'\n')
proof={'passed':True,'scope':'Actual optional-engine Vitis composition and complete control/header/shell validation. Eleven exact-image whole current-frontend cases cover all four memory/stream selections; two real engine-free graphs exercise publication and actual SDK headers for1/2/4 physical memory counts and absent/empty seeds. Extra memory counts are generic library tests, while whole Vitis compiles use its one actual memory port.','compiler_sha256':image,'compiler_promoted':False,'native_archive':str(native),'native_archive_sha256':sha(native),'source_executable_archive':str(archive),'source_executable_archive_sha256':sha(archive),'matrix_compiled':11,'actual_runtime_sdk_cases':11,'all_four_memory_stream_selections':True,'engine_free_whole_cases':8,'no_external_memory_whole_cases':4,'private_publication_cases':12,'private_sdk_header_cases':12,'atomic_negatives':26,'caller_module_definitions_preserved':1499,'stream_regression_cases':2,'stream_regression_byte_identical_products':28,'stream_regression_path_only_products':2,'cpu_regression_byte_identical_products':11,'cpu_regression_path_only_products':1,'physical_shim_test_binary_unchanged_from_executed_reference_test':True,'test_harness_null_suffix_crash_resolved':True,'full_matrix_complete':False,'remaining_scope':['GroundTest and other native bridge classes','multiple BlockDev','large-source ID echoes','nonempty ILA and remaining option families','complete target/profile/platform matrix'],'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Frozen optional-engine checkpoint:',len(files),'artifacts;',len(frozen['files']),'native snapshots;11 whole compiles;12 API+SDK cases;26 atomic negatives;all4 memory/stream selections',flush=True)

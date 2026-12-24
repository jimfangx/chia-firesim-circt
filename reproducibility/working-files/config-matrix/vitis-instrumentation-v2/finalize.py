from pathlib import Path
import json,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text());native=w/'build-snapshot/manifest.json';frozen=read(native);image=frozen['compiler_sha256'];assert image=='49eeaa2e4a916bb946c94da0436c71113318b8ec0d5294f3fc75230783578254';byname={x['original']:x for x in frozen['files']}
for x in frozen['files']:assert sha(x['snapshot'])==x['sha256'],x['snapshot']
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build'] and build['protected_preserved']
for group in ['source_sha256','binary_sha256']:
 for p,h in build[group].items():assert byname[p]['sha256']==h,p
probe=read(w/'probe-build.json');paths=set([w/'publication-probe',w/'publication-probe.o']);assert sha(w/'publication-probe')==probe['binary_sha256']
for p,h in probe['object_sha256'].items():
 assert sha(p)==h,p
 if p in byname:assert byname[p]['sha256']==h,p
 else:assert Path(p)==w/'publication-probe.o'
for name in ['publication-probe-run.json','csv-publication-probe-run.json']:
 run=read(w/name);assert run['returncode']==0 and run['binary_preserved'] and run['binary_sha256']==probe['binary_sha256'];assert sha(run['command'][1])==run['input_sha256'];paths.add(Path(run['command'][1]))
probes=[read(w/n) for n in ['assertion-publication.json','csv-assertion-publication.json']]
for p in probes:assert p['passed'] and p['instrumentationHosts']==2 and p['atomicNegatives']==12 and p['moduleBodiesPreserved']>1000
abi=read(w/'collateral-verification.json');assert abi['passed'] and abi['case_count']==6
for case in abi['cases']:
 assert case['compiler_sha256']==image and case['returncode']==0 and case['assertion_hosts']>0
 if case['target'].startswith('firechip.'):assert case['csv_hosts']==1
 p=Path(case['receipt']);assert sha(p)==case['receipt_sha256'];row=read(p);assert row['status']=='compiled';d=p.parent/'candidate';paths.add(p)
 for name,h in {**row['products'],**case['output_annotations']}.items():assert sha(d/name)==h,name;paths.add(d/name)
 for p,h in case['runtime_header_sha256'].items():assert sha(p)==h,p;paths.add(Path(p))
 assert sha('/usr/bin/c++')==case['compiler_binary_sha256']
coverage=r/'.local/config-matrix/vitis-instrumentation-v2-coverage-20261120/coverage.json';report=read(coverage);assert report['compiler_sha256']==image and report['counts']['compiled']==6 and not report['excluded_evidence'];assert all(x['status']=='compiled' for x in report['evidence']);paths.add(coverage)
reg=read(w/'main-regression-verification.json');cpu=read(w/'cpu-instrumentation-verification.json');assert reg['passed'] and cpu['passed'] and reg['compiler_sha256']==cpu['current_compiler_sha256']==image
for p in [reg,cpu]:assert len(p['byte_identical_products'])==11 and len(p['path_only_products'])==1
assert cpu['actual_instrumentation_counts']=={'Assert':1,'AutoCounter':1}
ctest=read(w/'ctest-status.json');assert ctest['passed'] and ctest['completed']==ctest['expected']==3
for name,row in ctest['results'].items():
 assert row['returncode']==0 and row['binary_preserved'];binary=r/'.local/goldengate-circt-tests'/('goldengate-'+name+'-test');assert sha(binary)==row['binary_sha256']==build['binary_sha256'][str(binary)]
 origin=Path(ctest['evidence_origin']).parent
 for suffix,key in [('-ctest.log','log_sha256'),('-LastTest.log','last_test_sha256')]:p=origin/(name+suffix);assert sha(p)==row[key];paths.add(p)
rtl=read(w/'assertion-rtl-status.json');assert rtl['returncode']==0 and rtl['binary_preserved'];origin=Path(rtl['evidence_origin']).parent
for suffix,key in [('-ctest.log','log_sha256'),('-LastTest.log','last_test_sha256')]:p=origin/('assertion-bridge-rtl'+suffix);assert sha(p)==rtl[key];paths.add(p)
paths.update(p for p in (r/'.local/goldengate-circt-tests/assertion-bridge-rtl').rglob('*') if p.is_file())
paths.add(r/'sims/firesim/sim/goldengate-circt/test/Transforms/AssertionBridgeRTLTest.py');paths.add(r/'sims/firesim/sim/goldengate-circt/test/Support/FPGAManagedDriverHeaderTest.md')
parent=r/'.local/config-matrix/vitis-ddr/verification.json';p=read(parent);assert p['passed'] and sha(p['source_executable_archive'])==p['source_executable_archive_sha256']
epoch=w/'epochs'/image;epoch.mkdir(parents=True,exist_ok=False)
paths.update(q for q in w.rglob('*') if q.is_file() and 'epochs' not in q.relative_to(w).parts and 'build-snapshot' not in q.relative_to(w).parts and (q.suffix in ['.json','.log','.cpp','.py','.h','.vh','.tcl','.d','.sv'] or q.name in ['plusarg_reader.v','firrtl_black_box_resource_files.f']))
files=[]
for path in sorted(paths):
 relative=path.relative_to(r) if path.is_relative_to(r) else Path('__external__')/path.relative_to('/')
 q=epoch/'files'/relative;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,q);h=sha(path);assert sha(q)==h;files.append({'original':str(path),'snapshot':str(q),'sha256':h,'bytes':path.stat().st_size})
archive=epoch/'manifest.json';archive.write_text(json.dumps({'files':files,'native_archive':str(native),'native_archive_sha256':sha(native),'parent_archive':p['source_executable_archive'],'parent_archive_sha256':p['source_executable_archive_sha256']},indent=2)+'\n')
proof={'passed':True,'scope':'Complete native Vitis synthesized assertions and nonempty CSV AutoCounter composition, control allocation and driver publication. Six exact-image current-frontend target/profile cells, actual runtime SDK constructor checks, real production graph atomic negatives, and existing CPU-managed regressions verified.','compiler_sha256':image,'compiler_promoted':False,'native_archive':str(native),'native_archive_sha256':sha(native),'source_executable_archive':str(archive),'source_executable_archive_sha256':sha(archive),'matrix_compiled':6,'actual_runtime_sdk_cases':6,'actual_assertion_cases':6,'actual_csv_cases':3,'memory_profiles':['base','FCFS16GBQuadRank','FRFCFS16GBQuadRankLLC4MB'],'actual_graph_publication_cases':2,'atomic_negatives':24,'native_ctest_suites':3,'assertion_rtl_simulation_passed':True,'cpu_regression_cases':2,'cpu_regression_byte_identical_products':22,'cpu_regression_path_only_products':2,'full_matrix_complete':False,'remaining_scope':['engine-free Vitis','additional bridge classes and multiple BlockDev','large source ID echoes','nonempty AutoILA','broader named targets and option combinations'],'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Frozen Vitis instrumentation checkpoint:',len(files),'artifacts;',len(frozen['files']),'native snapshots;6 SDK-checked cells;24 atomic negatives;2 CPU regressions',flush=True)

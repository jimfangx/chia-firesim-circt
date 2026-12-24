from pathlib import Path
import hashlib,json,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-ddr';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text());native=w/'build-snapshot/manifest.json';frozen=read(native);image=frozen['compiler_sha256'];assert image=='f6e8d654356040091a67155a861f350e5fb76ce82c404ecd4a8d19170740b88d'
byname={x['original']:x for x in frozen['files']}
for x in frozen['files']:assert sha(x['snapshot'])==x['sha256'],x['snapshot']
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build'] and build['protected_preserved']
for group in ['source_sha256','binary_sha256']:
 for p,h in build[group].items():assert byname[p]['sha256']==h,p
reg=read(w/'main-regression-verification.json');assert reg['passed'] and reg['compiler_sha256']==image and len(reg['byte_identical_products'])==11 and len(reg['path_only_products'])==1
for name,h in reg['current_products'].items():assert sha(w/'main-regression'/name)==h,name
coverage=r/'.local/config-matrix/vitis-ddr-coverage-20261120/coverage.json';report=read(coverage);assert report['compiler_sha256']==image and report['counts']['compiled']==10 and report['counts']['compile_failed']==1 and not report['excluded_evidence']
abi=read(w/'collateral-verification.json');assert abi['passed'] and abi['case_count']==10
paths=set([coverage])
for case in abi['cases']:
 assert case['compiler_sha256']==image and case['returncode']==0
 p=Path(case['receipt']);assert sha(p)==case['receipt_sha256'];row=read(p);assert row['status']=='compiled';paths.add(p);d=p.parent/'candidate'
 for name,h in {**row['products'],**case['output_annotations']}.items():assert sha(d/name)==h;paths.add(d/name)
 assert case['assertion_hosts']==case['csv_hosts']==0
assert sum(c['print_hosts'] for c in abi['cases'])==2
parent=r/'.local/config-matrix/fpga-managed-driver/verification.json';p=read(parent);assert p['passed'] and sha(p['source_executable_archive'])==p['source_executable_archive_sha256']
epoch=w/'epochs'/image;epoch.mkdir(parents=True,exist_ok=False)
paths.update(q for q in w.rglob('*') if q.is_file() and 'epochs' not in q.relative_to(w).parts and 'build-snapshot' not in q.relative_to(w).parts and (q.suffix in ['.json','.log','.cpp','.py','.h','.vh','.tcl'] or q.name=='FireSim-generated.sv'))
files=[]
for path in sorted(paths):
 q=epoch/'files'/path.relative_to(r);q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,q);h=sha(path);assert sha(q)==h;files.append({'original':str(path),'snapshot':str(q),'sha256':h,'bytes':path.stat().st_size})
archive=epoch/'manifest.json';archive.write_text(json.dumps({'files':files,'native_archive':str(native),'native_archive_sha256':sha(native),'parent_archive':p['source_executable_archive'],'parent_archive_sha256':p['source_executable_archive_sha256']},indent=2)+'\n')
proof={'passed':True,'scope':'DDR branch correction in the integrated Vitis compiler. Ten exact-image complete current-frontend cells and their actual runtime SDK/collateral checks pass; synthesized assertions are the one expected unsupported failure in this historical image. Empty CSV/ILA flag cells do not establish actual generated instrumentation support.','compiler_sha256':image,'compiler_promoted':False,'native_archive':str(native),'native_archive_sha256':sha(native),'source_executable_archive':str(archive),'source_executable_archive_sha256':sha(archive),'matrix_compiled':10,'matrix_compile_failed':1,'actual_runtime_sdk_cases':10,'actual_print_cases':2,'actual_csv_cases':0,'actual_assertion_cases':0,'main_regression_byte_identical_products':11,'main_regression_path_only_products':1,'full_matrix_complete':False,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Frozen Vitis DDR checkpoint:',len(files),'artifacts;',len(frozen['files']),'native snapshots;10 SDK-checked whole compiles',flush=True)

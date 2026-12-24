from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text());native=w/'build-snapshot/manifest.json';manifest=read(native);frozen={x['original']:x for x in manifest['files']}
for x in manifest['files']:assert sha(x['snapshot'])==x['sha256'],x['snapshot']
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build']
for group in ['source_sha256','binary_sha256']:
 for p,h in build[group].items():assert frozen[p]['sha256']==h,p
image=manifest['compiler_sha256'];assert image=='9a973cb74df003b538b719d0a075217b49ee09d7a691db9f284b34e0f5e89188'
official=read(w/'official-build.json')
for p,h in official['object_sha256'].items():assert frozen[p]['sha256']==h,p
runs=read(w/'official-runs.json')
for mode in ['control25','vitis']:
 j=read(w/('official-'+mode)/'run.json');assert j['passed'] and j['publicationCases']==5 and j['atomicNegatives']==30 and j['widgetKinds']==12
 assert runs[mode]['returncode']==0 and runs[mode]['binary_preserved'] and sha(runs[mode]['command'][0])==official['binary_sha256']
abi=read(w/'official-runtime.json');assert abi['passed'] and abi['case_count']==10 and abi['widget_kinds']==12
for case in abi['cases']:
 for key in ['header_sha256','source_sha256']:
  for p,h in case.get(key,{}).items():assert sha(p)==h,p
for name in ['main-collateral-verification.json','main-rtl-verification.json','main-regression-verification.json']:
 assert read(w/name)['passed'],name
main=read(w/'main-vitis-run.json');assert main['returncode']==0 and main['compiler_preserved'] and main['compiler_sha256']==image
for p,h in main['products'].items():assert sha(w/'main-vitis-aes'/p)==h,p
reg=read(w/'main-regression-verification.json');assert reg['compiler_sha256']==image and len(reg['byte_identical_products'])==11 and len(reg['path_only_products'])==1
for name,h in reg['current_products'].items():assert sha(w/'main-regression'/name)==h,name
ctest=read(w/'ctest-status.json');assert ctest['passed'] and ctest['completed']==ctest['expected']==4
for name,case in ctest['results'].items():assert case['returncode']==0 and case['binary_preserved'] and sha(w/(name+'-ctest.log'))==case['log_sha256'] and sha(w/(name+'-LastTest.log'))==case['last_test_sha256']
parent=r/'.local/config-matrix/vitis-shim/verification.json';p=read(parent);archive=Path(p['source_executable_archive']);assert p['passed'] and sha(archive)==p['source_executable_archive_sha256']
epoch=w/'epochs'/image;epoch.mkdir(parents=True,exist_ok=False);files=[]
paths=[p for p in w.rglob('*') if p.is_file() and not p.is_relative_to(epoch) and 'epochs' not in p.relative_to(w).parts and 'build-snapshot' not in p.relative_to(w).parts and (p.suffix in ['.json','.log','.h','.cpp','.py','.tcl','.vh'] or p.name=='FireSim-generated.sv')]
for path in paths:
 q=epoch/'files'/path.relative_to(r);q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,q);h=sha(path);assert sha(q)==h;files.append({'original':str(path),'snapshot':str(q),'sha256':h,'bytes':path.stat().st_size})
archive=epoch/'manifest.json';archive.write_text(json.dumps({'files':files,'native_archive':str(native),'native_archive_sha256':sha(native),'parent_archive':p['source_executable_archive'],'parent_archive_sha256':p['source_executable_archive_sha256']},indent=2)+'\n')
proof={'passed':True,'scope':'First complete Main Vitis integration, frozen compiler 9a973. Publication covers 12 runtime widget kinds; complete actual-source AES Vitis RTL/collateral and existing U250 regression verified. This historical image predates the DDR branch and instrumentation fixes.','compiler_sha256':image,'compiler_promoted':False,'native_archive':str(native),'native_archive_sha256':sha(native),'source_executable_archive':str(archive),'source_executable_archive_sha256':sha(archive),'header_publication_cases':10,'atomic_negatives':60,'runtime_widget_kinds':12,'actual_runtime_sdk_cases':10,'full_main_vitis_case':'chipyard.AES256ECBRocketConfig','main_rtl_bytes':read(w/'main-rtl-verification.json')['native_bytes'],'main_regression_byte_identical_products':11,'main_regression_path_only_products':1,'ctest_suites':4,'full_matrix_complete':False,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Archived integrated Vitis publication/Main evidence:',len(files),'files;',len(frozen),'native source/object snapshots',flush=True)

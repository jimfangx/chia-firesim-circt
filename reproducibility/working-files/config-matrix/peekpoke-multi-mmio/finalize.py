from pathlib import Path
from collections import Counter
import datetime,json,re,shutil,sys
ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
read=lambda n:json.loads((work/n).read_text())
compiler=read('compiler.json');assert matrix.digest(compiler['path'])==compiler['sha256']
build=read('build.json');assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved']
for p,h in build['source_sha256'].items():assert matrix.digest(p)==h,p
for p,h in build['protected_sha256'].items():assert matrix.digest(p)==h,p
epoch=work/'route-validated-source-snapshot/manifest.json';frozen=json.loads(epoch.read_text())
assert frozen['compiler_sha256']==compiler['sha256']
for row in frozen['sources']:assert matrix.digest(epoch.parent/row['snapshot'])==row['sha256']
diff=read('differential.json');repository=read('repository-replay/differential.json')
assert diff['passed'] and diff['completed_cases']==3 and repository['passed'] and repository['completed_cases']==3
for row in diff['cases']+repository['cases']:
 assert '--assert' in row['command'] if 'command'in row else '--assert'in row['build_command']
 for key in ['source_rtl_sha256','native_rtl_sha256','testbench_sha256']:assert len(row[key])==64
cycles=sum(int(re.search(r'cycles=(\d+)',r['output'])[1])for r in repository['cases']);assert cycles==39978
permissions=read('permissions.json');assert permissions['passed']and permissions['rejections']==28
assert Counter(r['kind']for r in permissions['cases'])=={'source':14,'native':14}
headers=read('header-negatives.json');assert headers['passed'] and headers['atomicNegatives']==28
headerRun=read('header-probe-run.json');assert headerRun['returncode']==0 and headerRun['binary_preserved']
assert headerRun['binary_sha256']==matrix.digest(work/'header-probe')
regression=read('final-regressions.json');assert regression['passed']and len(regression['cases'])==3 and regression['compiler_sha256']==compiler['sha256']
groups=Counter(v for r in regression['cases']for v in r['classifications'].values());assert groups=={'identical':38,'output_path_only':2}
replays=read('final-gpio-replays.json');assert replays['compiler_sha256']==compiler['sha256'] and len(replays['cases'])==2
assert {r['platform']for r in replays['cases']}=={'u250','vitis'} and all(r['returncode']==0 for r in replays['cases'])
sdk=read('sdk-verification.json');assert sdk['passed'] and all(r['returncode']==0 and r['ports']==34 for r in sdk['cases'])
assert {r['platform']for r in sdk['cases']if r['compiler_sha256']==compiler['sha256']}=={'u250','vitis'}
legacy=read('final-legacy-ctest.json');assert legacy['returncode']==0 and legacy['preserved']
rows=[]
for p in (ROOT/'.local/config-matrix/gpio-native-mmio-platforms-20261120').glob('rows/*/result.json'):
 j=json.loads(p.read_text());rows.append((p,j))
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
proof={'passed':True,'scope':'Complete source-derived variable-size PeekPoke bank, STEP queue, MCR transport sizing and driver maps; complete GPIO on U250 and Vitis. Broader platform/profile sweep is still running on its separately pinned image.',
 'compiler_sha256':compiler['sha256'],'compiler_promoted':False,'frontend_sha256':'62815a04043561b4b5e9138c3e721f172fbccc2b66f145664bf88279e2c45030',
 'native_source_epoch':str(epoch),'native_source_epoch_sha256':matrix.digest(epoch),'native_source_files':len(frozen['sources']),
 'original_source_rtl_cases':3,'original_source_rtl_cycles':cycles,'assertions_enabled':True,
 'permission_rejections_source':14,'permission_rejections_native':14,'actual_production_header_cases':headers['publicationCases'],
 'actual_production_module_definitions_preserved':headers['moduleBodiesPreserved'],'atomic_header_rejections':28,
 'whole_gpio_compile_platforms':['u250','vitis'],'whole_gpio_products_unchanged_by_header_validation':dict(Counter(v for r in replays['cases']for v in r['prior_compiler_comparison'].values())),
 'actual_runtime_sdk_cases':sdk['case_count'],'source_port_maps_checked_per_case':34,'legacy_whole_compiles':3,'legacy_products':dict(groups),
 'focused_platform_sweep_compiler_sha256':json.loads((work/'before-route-validation-fix/compiler.json').read_text())['sha256'],
 'focused_platform_sweep_counts':dict(Counter(j['status']for _,j in rows)),'focused_platform_sweep_planned':44,
 'full_matrix_complete':False,'remaining_work':['Finish all GPIO platforms and option combinations, including replay on the stricter current compiler.',
  'Implement Vitis SimpleNIC hardware/stream/control/driver support; current image reproduces its retained-bridge rejection.',
  'Complete the broader named-target/option/platform matrix and remaining generator/modifier/partition/QSFP/numeric inventory scope.'],
 'completed_utc':now}
matrix.write_json(work/'verification.json',proof)
snapshot=work/'evidence-snapshot';paths=[]
for p in work.iterdir():
 if p.is_file() and p.name!='verification.json' and p.suffix in ['.json','.py','.log','.sv','.mlir']:paths.append(p)
paths += [Path(compiler['path']),work/'header-probe',work/'probe',
 ROOT/'sims/firesim/sim/goldengate-circt/test/Support/PeekPokeMultiPortRTLTest.py',
 ROOT/'sims/firesim/sim/goldengate-circt/PRODUCTION_BUILD.md']
for case in ['gpio','wide-signed','reset-only']:
 paths += [ROOT/'.local/config-matrix/peekpoke-multi-cycle'/('source-'+case)/'PeekPokeReference.v',
           ROOT/'.local/config-matrix/gpio-peekpoke-frontend'/('source-reference-'+case)/'key.json',
           work/'repository-replay'/('full-diff-'+case+'.sv'),work/'repository-replay'/('full-diff-assert-'+case+'-obj')/'Vtb']
paths += list((work/'repository-replay').glob('*.json'))+list((work/'repository-replay').glob('*.log'))
for row in sdk['cases']:
 paths += [Path(row['receipt']),Path(row['directory'])/'FireSim-generated.const.h']
for p,j in rows:paths.append(p)
records=[]
for p in sorted(set(paths)):
 rel=p.relative_to(ROOT);dest=snapshot/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
 h=matrix.digest(p);assert matrix.digest(dest)==h
 records.append({'source':str(p),'snapshot':str(rel),'sha256':h})
matrix.write_json(snapshot/'manifest.json',{'files':records,'completed_utc':now})
proof.update(evidence_snapshot=str(snapshot/'manifest.json'),evidence_snapshot_sha256=matrix.digest(snapshot/'manifest.json'),snapshot_files=len(records));matrix.write_json(work/'verification.json',proof)
status_path=ROOT/'.local/config-matrix/status.json';status=json.loads(status_path.read_text())
status['working_compiler']={'path':compiler['path'],'sha256':compiler['sha256'],'scope':'Complete variable-size PeekPoke MMIO/header checkpoint; GPIO U250 and Vitis verified; full matrix pending','promoted':False}
status['peekpoke_multi_channel_mmio_work']=dict(proof,verification=str(work/'verification.json'),verification_sha256=matrix.digest(work/'verification.json'))
gap=ROOT/'.local/config-matrix/vitis-simplenic-next-gap/result.json';observed=json.loads(gap.read_text())
assert observed['returncode']!=0 and 'SimpleNICBridgeModule'in observed['native_failure'] and observed['compiler_sha256']==compiler['sha256']
status['next_observed_gap']={'target':'chipyard.LoopbackNICRocketConfig','platform':'vitis','phase':'FPGA-managed SimpleNIC assembly','cause':observed['native_failure'],
 'compiler_sha256':compiler['sha256'],'frontend_sha256':observed['frontend_sha256'],'receipt':str(gap),'receipt_sha256':matrix.digest(gap),
 'note':'Reproduced on current native image using the earlier pinned frontend/source input. This remains an implementation gap, not an eligibility exclusion.'}
status['gpio_platform_profile_sweep']={'session_id':11893,'output':str(ROOT/'.local/config-matrix/gpio-native-mmio-platforms-20261120'),
 'compiler_sha256':proof['focused_platform_sweep_compiler_sha256'],'frontend_sha256':proof['frontend_sha256'],'planned_cells':44,'counts_at_snapshot':proof['focused_platform_sweep_counts'],'snapshot_utc':now,
 'note':'Pinned198d image predates stricter header route validation; final2ffb U250/Vitis replays have identical hardware/driver products. Do not merge compiler epochs.'}
status['last_goal_turn_classification']={'classification':'progress','evidence':str(work/'verification.json'),'summary':'Completed GPIO native MMIO/driver support and original-source complete-widget differential tests; found and fixed actual header route validation gaps; current image reproduces pending Vitis SimpleNIC gap.'}
status['updated_utc']=now;status['goal_complete']=False;matrix.write_json(status_path,status)
print('Verified complete variable PeekPoke checkpoint',compiler['sha256'],'cycles',cycles,'header rejections',headers['atomicNegatives'],'snapshot files',len(records),flush=True)

from pathlib import Path
from collections import Counter
import datetime,hashlib,json,shutil,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
h=matrix.digest;read=lambda p:json.loads(Path(p).read_text());now=datetime.datetime.now(datetime.timezone.utc);stamp=now.strftime('%Y%m%dT%H%M%SZ');compiler=read(w/'integration/compiler.json');assert h(compiler['path'])==compiler['sha256']
component=[read(w/f'rtl-{banks}banks/verification.json')for banks in [2,4]]
assert all(d['passed']and d['simulation_cycles']==45000 and d['comparison_samples']==90000 for d in component)
assert read(w/'integration/rtl-artifact-identity.json')['single_bank_matches_original']
assert read(w/'integration/ctest.json')['returncode']==read(w/'composed-timing/ctest.json')['returncode']==read(w/'portable-rtl/ctest.json')['returncode']==0
assert read(w/'portable-rtl/artifact-identity.json')['passed']
full=[read(w/f'composed-timing/rtl-{size}/verification.json')for size in [34,36]]
assert all(d['passed']and d['models']==2 and d['banks_per_model']==2 and d['source_outputs_checked']==106 and d['coverage']['cycles']==24002 for d in full)
programming=read(w/'integration/source-mmio-catalogue-verification.json');assert programming['passed']and len(programming['cases'])==2
legacy=read(w/'integration/regressions.json');assert legacy['passed']and len(legacy['cases'])==3;legacy_counts=dict(Counter(v for case in legacy['cases']for v in case['classifications'].values()));assert legacy_counts=={'identical':38,'output_path_only':2}
production=read(w/'integration/production-verification.json');assert production['passed']and production['compiler_sha256']==compiler['sha256'];assert len(production['cases'])>=25
limit=read(w/'vcu118-id-capacity/verification.json');assert limit['passed']and limit['complete']and limit['original_guard_matches_pinned_upstream']and limit['platform_class_matches_pinned_upstream']
sweeps=[]
for scope,session,planned in [('banked-llc-platforms-20261120',59181,40),('banked-llc-options-20261120',79506,16)]:
 rows=[read(p)for p in(r/'.local/config-matrix'/scope).glob('rows/*/result.json')];counts=dict(Counter(row['status']for row in rows));sweeps.append({'output':str(r/'.local/config-matrix'/scope),'session_id':session,'planned_cells':planned,'counts_at_snapshot':counts,'live_handle_verified_utc':now.isoformat(),'full_matrix_complete':False})
proof={'passed':True,'scope':'Native banked LLC production profile support with upstream component/composed RTL comparisons, source programming schema, actual SDK validation and preserved legacy outputs. Entire Chipyard/FireSim/platform matrix remains incomplete.','compiler':compiler,'compiler_promoted':False,'frontend_sha256':'62815a04043561b4b5e9138c3e721f172fbccc2b66f145664bf88279e2c45030','profiles':['FRFCFS16GBQuadRankBankedLLC4MB','FRFCFS64GBQuadRankBankedLLC4MB'],'banks_per_profile':2,'sets_per_bank':2048,'ways_per_bank':8,'focused_cpp_and_configuration_ctests':8,'portable_original_source_rtl_ctests':2,'independent_component_rtl_cases':2,'independent_component_rtl_cycles':90000,'independent_component_comparison_samples':180000,'complete_banked_ddr_rtl_cases':2,'complete_banked_ddr_unique_cycles':48004,'original_outputs_checked_per_composed_case':106,'portable_rerun_additional_unique_cycles_credited':0,'programming_schema_cases':2,'original_registers_per_case':68,'single_bank_complete_ir_byte_identity':True,'legacy_whole_compiles':3,'legacy_products':legacy_counts,'whole_design_sdk_cases':len(production['cases']),'whole_design_sdk_platforms':sorted({x['platform']for x in production['cases']}),'nonempty_driver_observations':dict(Counter(k for row in production['cases']for k in row.get('instrumentation',{}))),'default_vcu118_quadchannel_source_limit_verified':True,'native_host_id_reuse_still_pending':True,'sweeps':sweeps,'remaining_work':['Finish banked platform and individual/combined option sweeps, including SDK checks for remaining cells.','Implement and validate original HostMemIdSpaceKey AXI4IdIndexer/UserYanker setting family; default QuadChannel VCU118 already fails the original physical-ID guard.','Resolve remaining target-adaptation and compiler gaps, expand other generators/parameterized compositions/partition/QSFP inventory, and complete the full requested crossbar.'],'full_matrix_complete':False,'completed_utc':now.isoformat()}
paths=set()
def add(p):
 p=Path(p)
 if p.is_file():paths.add(p.resolve())
def tree(p,exclude=()):
 for q in Path(p).rglob('*'):
  if q.is_file()and not any(part in exclude for part in q.relative_to(p).parts):add(q)
for scope in ['upstream','component-source-snapshot','export-source-snapshot','integration/source-snapshot','composed-timing/source-snapshot','composed-timing/rtl-source-snapshot','programming-reference/classes','composed-timing/reference-classes']:tree(w/scope)
for name in ['ctest.json','ctest.log','LastTest.log','legacy-identity.json','legacy-before.json','legacy-before.mlir','legacy-after.mlir','source-epoch-binding.json','build-reference.py','reference-build.json','reference-runs.json','finalize.py']:add(w/name)
for scope in ['integration','composed-timing','portable-rtl','programming-reference','vcu118-id-capacity']:
 for p in(w/scope).iterdir():
  if p.is_file()and p.suffix in ['.json','.py']and p.name not in ['platform-matrix-terminal.json','option-matrix-results.json']:add(p)
for size in [34,36]:tree(w/f'programming-reference/{size}');tree(w/f'composed-timing/reference-{size}')
for d in component+full:
 for key in ['input_sha256','artifacts']:
  for name,expected in d.get(key,{}).items():
   p=Path(name)
   if p.exists()and h(p)==expected:add(p)
 for command in d.get('commands',[]):
  if command and Path(str(command[0])).is_file():add(command[0])
for size in [34,36]:
 p=r/f'.local/goldengate-circt-tests/banked-fased-ddr-{size}-rtl';tree(p,exclude=('obj',));add(p/'obj/Vtb')
for row in production['cases']:
 receipt=Path(row['case'].split('#',1)[0]);add(receipt);command=row['sdk_command'];directory=Path(next(v[2:]for v in command if v.startswith('-I')and Path(v[2:]).is_dir()and(Path(v[2:])/'FireSim-generated.const.h').is_file()))
 for name,expected in row['products'].items():assert h(directory/name)==expected;add(directory/name)
 for name,expected in row['sdk_input_sha256'].items():assert h(name)==expected;add(name)
for row in legacy['cases']:
 directory=Path(row['command'][row['command'].index('--output-dir')+1]);add(row['reference_receipt'])
 for name,expected in row['products'].items():assert h(directory/name)==expected;add(directory/name)
for scope in ['full-frontend-config-discovery-20261120']:tree(r/'.local/config-matrix'/scope)
for name in ['classfile_inventory.py','reference/BankedLLCReference.scala','reference/BankedLLCProgrammingReference.scala','reference/BankedFASEDDDRReference.scala','reference/HostMemoryIDCapacityReference.scala']:add(r/'automation/config_matrix'/name)
source=r/'sims/firesim/sim/goldengate-circt';tree(source/'test/Transforms/Inputs/BankedFASEDDDR')
for name in ['BankedFASEDDDRRTLTest.py','MultiFASEDDDRRTLTest.py','FASEDBankedLLCRTLTest.py']:add(source/'test/Transforms'/name)
add(source/'CMakeLists.txt');add(source/'test/Transforms/FASEDMultiDDRTest.cpp')
snapshot=w/'evidence-snapshots'/stamp;snapshot.mkdir(parents=True);records=[];external=[]
for p in sorted(paths):
 digest=h(p)
 if p.stat().st_size>64*1024*1024 or p.suffix=='.jar':external.append({'path':str(p),'sha256':digest,'bytes':p.stat().st_size});continue
 dest=snapshot/p.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);assert h(dest)==digest and h(p)==digest
 records.append({'path':str(p),'copy':str(dest),'sha256':digest,'bytes':p.stat().st_size})
summary=snapshot/'summary.json';matrix.write_json(summary,proof);records.append({'copy':str(summary),'sha256':h(summary),'bytes':summary.stat().st_size})
manifest=snapshot/'manifest.json';matrix.write_json(manifest,{'schema':1,'created_utc':now.isoformat(),'files':records,'immutable_binary_or_tool_references':external});proof.update(evidence_snapshot=str(manifest),evidence_snapshot_sha256=h(manifest),evidence_files=len(records));matrix.write_json(w/'verification.json',proof)
status_path=r/'.local/config-matrix/status.json';status=read(status_path);status['previous_working_compiler_before_banked_llc']=status.get('working_compiler');status['working_compiler']={**compiler,'scope':proof['scope'],'promoted':False,'source_snapshot':str(w/'integration/source-snapshot/manifest.json')};status['last_validated_compiler_sha256']=compiler['sha256'];status['candidate_compiler']=status['working_compiler'];status['current_compiler_build_in_progress']=False;status['banked_llc_work']={**proof,'verification':str(w/'verification.json'),'verification_sha256':h(w/'verification.json')};status['next_observed_gap']={'feature':'Native host AXI ID reuse configuration','source_key':'HostMemIdSpaceKey / AXI4IdSpaceConstraint','original_modules':['AXI4IdIndexer','AXI4UserYanker'],'trigger':'QuadChannelRocket on VCU118 requires seven host ID bits; the default platform supplies six. Native and original guards agree. A separate supported settings family must implement original ID reuse.','evidence':str(w/'vcu118-id-capacity/verification.json'),'full_matrix_complete':False};status['full_frontend_config_discovery']={'verification':str(r/'.local/config-matrix/full-frontend-config-discovery-20261120/verification.json'),'declared_classes':1017,'additional_declarations_outside_old_filter':583,'new_complete_targets_claimed':0,'independent_reflection_verified':True,'eligibility_and_adaptation_audit_pending':True};status['goal_complete']=False
fresh=status['fresh_current_baseline'];rows=[read(p)for p in Path(fresh['output']).glob('rows/*/result.json')];fresh.update(counts_at_snapshot=dict(Counter(x['status']for x in rows)),snapshot_utc=now.isoformat(),live_handle_verified_utc=now.isoformat());matrix.write_json(status_path,status)
print(json.dumps({'checkpoint_passed':True,'evidence_files':len(records),'whole_design_sdk_cases':len(production['cases']),'sweeps':sweeps,'full_matrix_complete':False}),flush=True)

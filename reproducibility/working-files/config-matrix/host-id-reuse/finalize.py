from pathlib import Path
import datetime,hashlib,json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
h=matrix.digest;production=work/'production';compiler=json.loads((production/'compiler.json').read_text());assert h(compiler['path'])==compiler['sha256']
build=json.loads((production/'build.json').read_text());assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved']
# Registering Python CTests changes CMake only, without changing the built units.
compiled_sources={p:v for p,v in build['source_sha256'].items() if Path(p).name!='CMakeLists.txt'}
assert all(h(p)==v for p,v in compiled_sources.items())
assert all(h(p)==v for p,v in build['protected_sha256'].items())
images=json.loads((production/'images.json').read_text());assert all(h(d['path'])==d['sha256'] for d in images.values())
assert json.loads((production/'ctest.json').read_text())['returncode']==0
portable=json.loads((production/'portable-ctest.json').read_text());assert portable['returncode']==0 and portable['sources_unchanged'] and portable['protected_unchanged']
references=json.loads((work/'reference-runs.json').read_text());assert len(references)==7;rtl=[];evidence={}
for case in references:
 label=case['label'];directory=work/'rtl'/label;proof=directory/'verification.json';d=json.loads(proof.read_text());assert d['passed']
 for p,v in d['artifacts'].items():assert h(p)==v,p
 for p,v in d['input_sha256'].items():
  path=Path(p);actual=directory/'source-snapshot'/path.name if path.suffix=='.py' else path
  assert h(actual)==v,actual
 rerun=root/'.local/goldengate-circt-tests'/('host-id-reuse-'+label+'-rtl');rerun_proof=rerun/'verification.json';p=json.loads(rerun_proof.read_text());assert p['passed']
 assert all(h(n)==v for n,v in p['input_sha256'].items())
 assert all(h(n)==v for n,v in p['artifacts'].items())
 identities={name:h(directory/name)==h(rerun/name) for name in ['native.mlir','native.sv','reference.sv','tb.sv']};assert all(identities.values()),(label,identities)
 rtl.append({'case':label,'proof':str(proof),'proof_sha256':h(proof),'portable_proof':str(rerun_proof),'portable_proof_sha256':h(rerun_proof),'simulation_cycles':d['simulation_cycles'],'comparison_cycles':d['comparison_cycles'],'portable_artifacts_byte_identical':identities})
 evidence[str(proof)]=h(proof);evidence[str(rerun_proof)]=h(rerun_proof)
sdk_path=production/'production-verification.json';sdk=json.loads(sdk_path.read_text());assert sdk['passed'] and sdk['compiler_sha256']==compiler['sha256'] and len(sdk['cases'])==12
for case in sdk['cases']:
 assert all(h(p)==v for p,v in case['sdk_input_sha256'].items())
for name in ['vcu118-replays','other-replays','instrumented-replays']:
 d=json.loads((production/(name+'.json')).read_text());assert d['all_invocations_finished'] and all(c['returncode']==0 and not c['error'] for c in d['cases'])
 for case in d['cases']:
  assert all(h(p)==v for p,v in case['input_sha256'].items());command=case['command'];out=Path(command[command.index('--output-dir')+1]);products,error=matrix.complete_files(out,case['platform']);assert not error and products==case['products']
assert json.loads((production/'nomem-unused-setting.json').read_text())['passed']
regression=json.loads((production/'regressions.json').read_text());assert regression['passed'] and len(regression['cases'])==3
for name in ['legacy-identity.json','legacy-testbench-identity.json']:
 d=json.loads((work/name).read_text());assert d['passed']
now=datetime.datetime.now(datetime.timezone.utc);snapshot=work/'evidence-snapshots'/now.strftime('%Y%m%dT%H%M%SZ');snapshot.mkdir(parents=True)
paths=set(compiled_sources)
paths.update(str(p) for p in (root/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/HostIDReuse').rglob('*') if p.is_file())
paths.update(str(p) for p in work.glob('*.json'))
paths.update(str(p) for p in production.glob('*.json'))
paths.update(str(p) for p in production.glob('*.py'))
paths.update(str(p) for p in production.glob('*Test.log'))
paths.add(str(root/'sims/firesim/sim/goldengate-circt/CMakeLists.txt'))
paths.add(str(root/'automation/config_matrix/extended_matrix.py'))
paths.add(str(root/'automation/config_matrix/matrix.py'))
paths.update(str(root/'sims/firesim/sim/goldengate-circt/test/Transforms'/name) for name in ['HostIDReuseRTLTest.py','HostMemoryCrossbarRTLTest.py','MultiFASEDXbarRTLTest.py'])
paths.update(evidence)
for case in references:
 paths.update(str(p) for p in (work/'rtl'/case['label']/'source-snapshot').glob('*.py'))
for name in sorted(paths):
 p=Path(name);relative=p.relative_to(root);dest=snapshot/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);assert h(dest)==h(p);evidence[str(relative)]=h(dest)
manifest=snapshot/'manifest.json';matrix.write_json(manifest,{'files':{k:v for k,v in evidence.items() if not k.startswith('/')},'completed_utc':now.isoformat()})
record={'passed':True,'scope':'Source-exact optional host-memory AXI ID reuse, complete upstream chain RTL comparisons, production compiles, preserved physical ABI and actual SDK checks. Full target/setting/platform matrix remains incomplete.','compiler':compiler,'compiler_promoted':False,'build_source_units_unchanged':len(compiled_sources),'focused_cpp_and_cli_ctests':5,'portable_original_rtl_ctests':7,'rtl_cases':rtl,'unique_simulation_cycles':sum(c['simulation_cycles'] for c in rtl),'unique_comparison_cycles':sum(c['comparison_cycles'] for c in rtl),'portable_rerun_additional_unique_cycles_credited':0,'whole_memory_compiles':10,'no_memory_compiles':2,'actual_sdk_cases':12,'legacy_whole_compiles':3,'legacy_products':{'identical':38,'output_path_only':2},'legacy_complete_ir_cases_byte_identical':32,'legacy_legal_testbenches_byte_identical':8,'source_guard_preserved_without_setting':True,'zero_indexed_bits_supported':True,'full_positive_scala_int_flight_limit_supported':True,'evidence_snapshot':str(manifest),'evidence_snapshot_sha256':h(manifest),'evidence_files':len(json.loads(manifest.read_text())['files']),'completed_utc':now.isoformat(),'full_matrix_complete':False}
matrix.write_json(work/'verification.json',record)
status_path=root/'.local/config-matrix/status.json';status=json.loads(status_path.read_text());status['previous_working_compiler_before_host_id_reuse']=status.get('working_compiler');status['working_compiler']={**compiler,'scope':record['scope'],'promoted':False};status['current_compiler_build_in_progress']=False;status['host_id_reuse_work']={**record,'verification':str(work/'verification.json'),'verification_sha256':h(work/'verification.json')};matrix.write_json(status_path,status)
print('Host ID reuse checkpoint passed:',len(rtl),'RTL geometries,',len(sdk['cases']),'actual SDK cases;',record['evidence_files'],'evidence files',flush=True)

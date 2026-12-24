from pathlib import Path
import datetime,gzip,hashlib,json
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=load(w/'compiler.json');native=load(w/'native-test.json');host=load(w/'host-test.json')
for tool in [compiler,native,host]:assert sha(tool['path'])==tool['sha256']
build=load(w/'build-status.json');assert build['returncode']==0
for n,h in build['source_sha256'].items():assert sha(cpp/n)==h,n
assert 'twenty-eight legacy geometries, twenty-one multiple-source geometries, forty-nine repeat and thirteen invalid-option atomic rejections passed' in (w/'unit.log').read_text()
assert '20 configurations, 72 models, 2664 source leaf drivers, 20 repeat and 8 atomic negative cases passed' in (w/'attachment-unit.log').read_text()
assert '100% tests passed out of 4' in (w/'focused-ctest.log').read_text()
assert '100% tests passed out of 3' in (w/'legacy-rtl-ctest.log').read_text()
rtl=load(w/'rtl-verification.json');assert rtl['passed'] and rtl['source_case_count']==8 and len(rtl['cases'])==16
assert sum(r['comparison_cycles'] for r in rtl['cases'] if r['mode']=='legal')==511984
assert sum(r['comparison_cycles'] for r in rtl['cases'] if r['mode']=='stress')==96000
for r in rtl['cases']:
 assert r['native_builder_sha256']==native['sha256']
 for n,h in r['sha256'].items():assert sha(n)==h,n
binding=load(w/'source-rtl-binding.json');assert binding['passed'] and binding['final_native_builder_sha256']==native['sha256'] and binding['additional_cycles_credited']==0
assert sha(binding['portable_test'])==binding['portable_test_sha256']
prov_path=cpp/'test/Transforms/Inputs/MultiFASEDXbar/provenance.json';prov=load(prov_path)
for key in ['source_sha256','dependency_sha256','toolchain_sha256']:
 for n,h in prov[key].items():assert sha(root/n)==h,n
for r in prov['oracles']:
 p=prov_path.parent/r['file'];assert sha(p)==r['sha256'] and hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==r['uncompressed_sha256']
assert load(w/'reference-scalac.json')['returncode']==0
assert len(load(w/'reference-generations.json'))==8 and all(r['returncode']==r['lowering_returncode']==0 for r in load(w/'reference-generations.json'))
oldhost=load(w/'source-rtl-reproduction-final.json');assert oldhost['passed'] and oldhost['final_builder_sha256']==host['sha256'] and len(oldhost['cases'])==6 and oldhost['additional_cycles_credited']==0
legacy=[]
for label in ['host-memory-crossbar-rtl','host-memory-crossbar-flight64-rtl','host-memory-crossbar-f1-rtl']:
 p=root/'.local/goldengate-circt-tests'/label/'verification.json';d=load(p);assert d['passed']
 for r in d['rows']:
  for n,h in r['sources'].items():assert sha(n)==h,n
 legacy.append({'label':label,'runs':len(d['rows']),'cycles':d['cycles'],'verification':str(p),'sha256':sha(p)})
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
implementation={n:sha(cpp/n) for n in ['CMakeLists.txt','include/goldengate/HostMemoryCrossbar.h','lib/Transforms/HostMemoryCrossbar.cpp','lib/Transforms/HostMemoryCrossbarAttachment.cpp','lib/Transforms/FPGATopShell.cpp','tools/goldengate.cpp','test/Transforms/HostMemoryCrossbarTest.cpp','test/Transforms/FASEDMultiHostTest.cpp','test/Transforms/MultiFASEDXbarRTLTest.py','test/MultiFASED.md']}
evidence={}
for n in ['build-status.json','compiler.json','native-test.json','host-test.json','pre-auditor-host-test.json','unit.log','attachment-unit.log','focused-ctest.log','legacy-rtl-ctest.log','rtl-verification.json','source-rtl-binding.json','source-rtl-reproduction-final.json','reference-scalac.json','reference-generations.json']:
 evidence[n]={'path':str(w/n),'sha256':sha(w/n)}
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'component_builder_sha256':native['sha256'],'host_builder_sha256':host['sha256'],'source_cases':8,'legal_comparison_cycles':511984,'stress_comparison_cycles':96000,'simulation_cycles':608000,'reset_cycles_excluded_from_legal_comparison':16,'component_legacy_geometries':28,'component_multiple_source_geometries':21,'maximum_model_count_unit_case':64,'component_repeat_rejections':49,'component_invalid_option_rejections':13,'attachment_unit_configurations':20,'attachment_unit_models':72,'attachment_source_leaf_checks':2664,'attachment_repeat_rejections':20,'attachment_invalid_rejections':8,'focused_integration_ctests':4,'legacy_source_suites':legacy,'native_source_scope':prov['source_scope'],'comparison_contract':rtl['comparison_contract'],'scope':'Component and synthetic attachment validation. Original-target production audits and complete regressions have separate receipts; these component results do not establish a complete multi-model simulator or full matrix.','full_multiple_fased_supported':False,'full_matrix_complete':False,'implementation_sha256':implementation,'evidence':evidence}
(w/'component-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

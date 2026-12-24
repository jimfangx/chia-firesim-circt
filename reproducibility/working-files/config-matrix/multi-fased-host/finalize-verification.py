from pathlib import Path
import datetime,gzip,hashlib,json,re
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-host';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(w/'compiler.json');native=load(w/'native-test.json');width=load(w/'width-test.json')
for x in [compiler,native,width]:assert sha(x['path'])==x['sha256']
build=load(w/'build-status.json');assert build['returncode']==0
for n,h in build['source_sha256'].items():assert sha(cpp/n)==h,n
unit=(w/'unit-final.log').read_text();assert '30 combinations, 108 models, 828 exact helper replays, 16 atomic rejections passed' in unit
assert '100% tests passed out of 6' in (w/'focused-ctest.log').read_text()
assert '100% tests passed out of 7' in (w/'initial-focused-ctest.log').read_text()
legacy=load(w/'legacy-width-reproduction.json');assert legacy['passed'] and legacy['fixture_sha256']==width['sha256'] and len(legacy['rows'])==5
for case in legacy['rows']:
 for p,h in case['tested_artifacts'].items():assert sha(p)==h
hi=load(w/'width-id-verification.json');assert hi['passed'] and hi['fixture_sha256']==width['sha256'] and len(hi['cases'])==4
for case in hi['cases']:
 assert case['passed'] and case['writes']==48 and case['reads']==30
 for p,h in case['artifact_sha256'].items():assert sha(p)==h
reports=[]
for label in ['multi-fased-host-source-rtl','multi-fased-host-postwidth-source-rtl']:
 p=root/'.local/goldengate-circt-tests'/label/'verification.json';d=load(p);assert d['passed']
 for case in d['cases']:
  assert case['passed'] and case['comparison_cycles']==23988 and case['simulation_cycles']==24000
  for n,h in case['sha256'].items():assert sha(n)==h,n
 reports.append(d)
assert sum(len(r['cases']) for r in reports)==6 and sum(r['comparison_cycles'] for r in reports)==143928 and sum(r['simulation_cycles'] for r in reports)==144000
reproduction=load(w/'source-rtl-reproduction-final.json');assert reproduction['passed'] and reproduction['final_builder_sha256']==native['sha256'] and len(reproduction['cases'])==6 and reproduction['comparison_cycles']==143928 and reproduction['simulation_cycles']==144000 and reproduction['additional_cycles_credited']==0
prov_path=cpp/'test/Transforms/Inputs/MultiFASEDHost/provenance.json';prov=load(prov_path);assert len(prov['oracles'])==6 and prov['initial_four_references_reproduced_exactly']
for key in ['source_sha256','dependency_sha256']:
 for n,h in prov[key].items():assert sha(root/n)==h,n
for case in prov['oracles']:
 p=prov_path.parent/case['file'];assert sha(p)==case['sha256'] and hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==case['uncompressed_sha256']
assert load(w/'reference-scalac.json')['returncode']==0
assert len(load(w/'reference-generations.json'))==6 and all(r['returncode']==r['lowering_returncode']==0 for r in load(w/'reference-generations.json'))
reg=load(w/'regression-identity.json');assert reg['passed'] and reg['compiler_sha256']==compiler['sha256'] and (reg['complete_compiles'],reg['byte_identical_products'],reg['relocated_resource_lists'])==(12,135,9)
prod=load(w/'production-verification.json');assert prod['passed'] and prod['compiler_sha256']==compiler['sha256'] and prod['native_builder_sha256']==native['sha256'] and (prod['original_target_profile_probes'],prod['actual_models'],prod['latency_host_models'],prod['latency_exact_helper_body_matches'],prod['latency_host_pipeline_routes'],prod['latency_nasti_axi_leaf_checks'])==(10,32,16,112,64,624)
assert sha(root/'.classpath_cache/firechip.jar')=='77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
evidence={}
for n in ['compiler.json','native-test.json','width-test.json','build-status.json','unit-final.log','focused-ctest.log','initial-focused-ctest.log','legacy-width-reproduction.json','width-id-verification.json','source-rtl-reproduction-final.json','regression-identity.json','production-verification.json','validated/checks-results.json','reference-scalac.json','reference-generations.json','named-source-cache-reuse.json']:
 p=w/n;evidence[n]={'path':str(p),'sha256':sha(p)}
for name,p in [('source_base',root/'.local/goldengate-circt-tests/multi-fased-host-source-rtl/verification.json'),('source_postwidth',root/'.local/goldengate-circt-tests/multi-fased-host-postwidth-source-rtl/verification.json'),('reference_provenance',prov_path)]:evidence[name]={'path':str(p),'sha256':sha(p)}
implementation={n:sha(cpp/n) for n in ['CMakeLists.txt','include/goldengate/FASEDHostStages.h','include/goldengate/FASEDHostWidthAdapter.h','lib/Transforms/FASEDHostMemory.cpp','lib/Transforms/FASEDHostWidthAdapter.cpp','lib/Transforms/FASEDAddressTranslation.cpp','lib/Transforms/FASEDReadDeinterleaver.cpp','lib/Transforms/FASEDHostMemoryBuffer.cpp','lib/Transforms/HostMemoryWriteArbiter.cpp','lib/Transforms/HostMemoryCrossbarAttachment.cpp','test/Transforms/FASEDMultiHostTest.cpp','test/Transforms/FASEDHostWidthAdapterTest.cpp','test/Transforms/MultiFASEDHostRTLTest.py','test/MultiFASED.md']}
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'width_builder_sha256':width['sha256'],'host_transport_stages':4,'unit_combinations':30,'unit_models':108,'unit_exact_helper_replays':828,'unit_atomic_rejections':16,'focused_suites_passed':11,'suite_scope':'Six final legacy unit CTests; five-case initial converter RTL CTest bound to the final fixture by exact IR/RTL/testbench reproduction; final native unit; base source RTL suite; post-width source RTL suite; independent high-ID converter suite. Repeated executions are not double-counted.','source_rtl_cases':6,'source_rtl_simulation_cycles':144000,'source_rtl_comparison_cycles':143928,'source_rtl_reset_cycles_excluded':72,'source_rtl_comparison_contract':reports[0]['comparison_contract'],'source_build_scope':prov['source_scope'],'converter_id_cases':4,'converter_full_width_read_ids':[r['selected_read_ids'] for r in hi['cases']],'converter_scope':hi['scope'],'complete_regression_compiles':12,'byte_identical_products':135,'path_only_resource_lists':9,'original_target_profile_probes':10,'actual_production_models':32,'latency_host_models':16,'latency_exact_helper_body_matches':112,'latency_host_pipeline_routes':64,'latency_nasti_axi_leaf_checks':624,'production_scope':prod['scope'],'full_multiple_fased_supported':False,'full_matrix_complete':False,'remaining_boundaries':['Multiple-source host arbitration and response/ID routing through physical platform constraints','Per-model generated driver headers','Independent multiple DDR timing pipelines','Remaining eligible matrix, wider generator/parameter/instrumentation axes, Vitis, FPGA-managed streams and banked/combined memory profiles'],'implementation_sha256':implementation,'evidence':evidence}
(w/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k not in ['implementation_sha256','evidence']},indent=2))

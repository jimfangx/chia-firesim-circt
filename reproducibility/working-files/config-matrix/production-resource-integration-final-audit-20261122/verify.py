from pathlib import Path
import json,hashlib,re
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());tools=root/'sims/firesim/sim/goldengate-circt/tools';routing=base/'production-resource-sdk-routing-20261122';pins={str(Path(__file__)):D(Path(__file__))};checks=[]
def proof(path,status):
 d=load(path);assert d['status']==status,(str(path),d['status']);pins[str(path)]=D(path)
 for p,h in d.get('input_sha256',{}).items():assert D(p)==h,p;pins[p]=h
 return d
flow=proof(base/'production-resource-entrypoint-20261122/production-flow-verification.json','passed_real_compile_publication_cache_invalidation_and_resource_cleanup');assert len(flow['native_invocations'])==2
cli=proof(base/'production-resource-entrypoint-20261122/CLI-verification.json','passed_actual_production_CLI_cache_bootstrap_and_policy_restoration');receipt=base/'production-resource-entrypoint-20261122/published/.goldengate-circt-complete.json';r=load(receipt);assert D(receipt)==cli['publication_receipt_sha256'];pins[str(receipt)]=D(receipt)
for item in r['outputs'].values():assert D(item['path'])==item['sha256'];pins[item['path']]=item['sha256']
for item in r['request']['resource_helpers']:assert D(item['path'])==item['sha256'];pins[item['path']]=item['sha256']
for p,h in r['resource_dependencies'].items():assert D(p)==h;pins[p]=h
checks.append('real_full_HLS_frozen1cd6_native_compile_twice_cold_cache_corruption_cleanup_and_actual_CLI')
proof(routing/'verification.json','passed_canonical_SDK_resource_wrapper_all_three_simulator_paths_and_legacy');proof(routing/'outer-verification.json','passed_normal_outer_compiler_and_all_seven_metasimulator_recipes_resource_routing');checks.append('canonical_SDK_three_paths_eight_dependency_targets_legacy_and_normal_outer_seven_recipes')
consumer=proof(base/'production-resource-package-consumer-20261122/verification.json','passed_actual_native_package_order_and_mixed_source_consumer');assert consumer['tool_sha256']==D(tools/'publication_resources.py');assert consumer['all256_input_values_match_original_plus8'] and consumer['actual_C++_resource_linked_and_executed'] and consumer['old_order_rejected_PKGNODECL'] and consumer['package_cycle_rejected'];export=load(base/'production-resource-package-consumer-20261122/native-export.json');assert export['returncode']==0
for p,h in export['input_sha256'].items():assert D(p)==h;pins[p]=h
payload=base/'production-resource-package-consumer-20261122/published/FireSim-generated.resource-payload.json';p=load(payload);assert D(payload)==consumer['payload_receipt_sha256'];assert p['resource_preprocessor_defines']==['FIRESIM'];pins[str(payload)]=D(payload)
for n,h in p['outputs'].items():q=payload.parent/n;assert D(q)==h;pins[str(q)]=h
for name in ['consumer','driver.cpp','build.log','unsorted.log','native-export.json','native-export.log','verify.py']:
 q=base/'production-resource-package-consumer-20261122'/name;pins[str(q)]=D(q)
checks.append('fresh_native_export_canonical_package_staging_256_RTL_values_actual_C++_runtime_and_negative_order_cycle_controls')
for log,count in [('LastTest.resource-regressions.log',29),('LastTest.bootstrap-current-fixtures.log',9)]:
 path=routing/log;text=path.read_text();assert re.search(r'Ran '+str(count)+r' tests in ',text) and '\nOK\n' in text and 'Test Passed.' in text;pins[str(path)]=D(path)
for n in ['FireSimCompilerSelectionTest.py','FireSimBootstrapOverlapTest.py']:
 p=root/'sims/firesim/sim/goldengate-circt/test/Support'/n;pins[str(p)]=D(p)
checks.append('registered_CTests_29_selection_resource_cache_cleanup_cases_and9_overlap_cancellation_cases')
sdk=root/'sims/firesim/sim/midas/src/main/cc/Makefile';old=load(routing/'source-before.json');assert D(sdk)==old[str(sdk)]['sha256'];pins[str(sdk)]=D(sdk)
for p,expected in [(root/'.classpath_cache/firechip.jar','77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'),(root/'.local/goldengate-circt-tests/goldengate-print-binding-test','840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45')]:assert D(p)==expected;pins[str(p)]=expected
for n,h in load(out/'source-after.json').items():assert D(root/n)==h;pins[str(root/n)]=h
for p in [out/'source-after.json',out/'production-resource-integration.patch']:pins[str(p)]=D(p)
assert all(D(p)==h for p,h in pins.items());record=dict(status='passed_canonical_production_resource_integration_native_cache_CLI_SDK_routing_and_RTL_C++_consumer',input_sha256=pins,checks=checks,canonical_SDK_makefile_unchanged=True,registered_Python_test_cases=38,actual_full_HLS_native_invocations=2,scope='Canonical production entrypoint, helpers, normal outer compiler/7simulator recipes, and SDK resource wrapper applied. Real native HLS publication/cache/cleanup, actual CLI cache hit, actual package-order RTL/C++ consumer, and production control/cancellation regressions verified separately. SDK source/flag/dependency expansion does not claim full SDK metasim link or commercial simulator execution. No additional Chipyard matrix cell, Radiance full consumer, final-compiler whole crossbar, bitstream or FPGA pass inferred.',full_matrix_complete=False)
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(pins),'artifacts')

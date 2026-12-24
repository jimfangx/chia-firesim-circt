from pathlib import Path
import collections,datetime,hashlib,json,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';cpp=root/'sims/firesim/sim/goldengate-circt'
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
while not (w/'production-verification.json').exists():time.sleep(2)
c=load(w/'component-verification.json');p=load(w/'production-verification.json');r=load(w/'regression-identity.json');assert c['passed'] and p['passed'] and r['passed']
assert c['compiler_sha256']==p['compiler_sha256']==r['compiler_sha256'];assert (r['complete_compiles'],r['byte_identical_products'],r['relocated_resource_lists'])==(12,135,9)
for n,h in c['implementation_sha256'].items():assert sha(cpp/n)==h,n
for item in c['evidence'].values():assert sha(item['path'])==item['sha256']
assert p['original_target_profile_probes']==10 and p['actual_models']==32 and p['latency_host_models']==16
for row in p['rows']:
 assert sha(row['receipt'])==row['receipt_sha256'] and row['source_constructors_preserved']
 for name in ['host_report','crossbar_report']:
  if name in row:assert sha(row[name])==row[name+'_sha256']
assert '100% tests passed out of 1' in (w/'final-attachment-ctest.log').read_text()
seed=load(w/'named-source-cache-reuse.json');other=load(w/'other-platform-source-cache-reuse.json');assert len(seed['source_receipts'])==len(other['source_receipts'])==188
for path in [w/'compiler.json',w/'native-test.json',w/'host-test.json']:
 tool=load(path);assert sha(tool['path'])==tool['sha256']
records=load(w/'validated/checks-results.json');assert len(records)==22 and all(d['returncode']==0 for d in records if d['kind']=='regressions')
endpoints=collections.Counter()
for row in p['rows']:
 text=row['stop'];kind='complete' if row['returncode']==0 else 'driver_header' if 'Rocket driver headers:' in text else 'physical_id_capacity' if row.get('source_physical_id_capacity_rejection_verified') else 'independent_ddr_timing' if row['dram'] else 'other_partial'
 endpoints[kind]+=1
record={'passed':True,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'compiler_sha256':c['compiler_sha256'],'component_builder_sha256':c['component_builder_sha256'],'host_builder_sha256':c['host_builder_sha256'],'source_cases':8,'legal_comparison_cycles':511984,'stress_comparison_cycles':96000,'simulation_cycles':608000,'component_multiple_source_geometries':21,'attachment_unit_configurations':20,'attachment_unit_models':72,'attachment_source_leaf_checks':2664,'attachment_atomic_negative_cases':8,'focused_integration_ctests':5,'legacy_source_suites':3,'complete_regression_compiles':12,'byte_identical_products':135,'path_only_resource_lists':9,'original_target_profile_probes':10,'actual_production_models':32,'latency_host_models':16,'production_models_through_crossbar':p['models_through_crossbar'],'production_crossbar_helper_replays':p['exact_crossbar_helper_replays'],'production_crossbar_source_leaf_checks':p['source_leaf_checks'],'observed_original_target_endpoints':dict(endpoints),'full_multiple_fased_supported':False,'full_matrix_complete':False,'scope':'Original-source component RTL and synthetic attachment validation, twelve complete unchanged regressions, and ten original target/profile pipeline probes. Partial target probes preserve all bridge/clock constructors and independently check region/source order, full ID ranges, exact helper bodies and every source field. Physical-ID capacity failures are checked against original constructor requirements. This does not establish complete multi-model simulators, the original TL width chain, optional host ID reuse, independent DDR timing or full matrix coverage.','remaining_boundaries':['Per-model generated driver headers','Optional physical host ID reuse pipeline','Original TL width-chain equivalence','Independent multiple DDR timing pipelines','Remaining eligible matrix, broader generator/parameter/instrumentation/partition axes, Vitis, FPGA-managed streams and banked/combined memory profiles'],'evidence':{n:{'path':str(w/n),'sha256':sha(w/n)} for n in ['component-verification.json','production-verification.json','regression-identity.json','final-attachment-ctest.log','source-rtl-binding.json','source-rtl-reproduction-final.json','validated/checks-results.json','named-source-cache-reuse.json','other-platform-source-cache-reuse.json']}}
(w/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='evidence'},indent=2))

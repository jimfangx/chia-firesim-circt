from pathlib import Path
import collections,hashlib,json,subprocess
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-token';tool=root/'.local/goldengate-circt-tests/goldengate-fased-multi-token-test'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
rows=[];compiler=load(work/'compiler.json');assert sha(compiler['path'])==compiler['sha256']
for receipt in sorted((work/'progress').glob('*/result.json')):
 d=load(receipt);assert d['compiler_sha256']==compiler['sha256'] and d['returncode']==1 and 'multiple FASED AW-ingress pipelines are unsupported' in d['stderr_tail']
 source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
 for n,h in d['inputs'].items():assert sha(source.parent/n)==h
 candidate=receipt.parent/'candidate';original=load(source.parent/'FireSim.anno.json');retained=load(candidate/'post-fame-fased-host-outstanding-all.json')
 def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
 assert not (constructors(original)-constructors(retained)),'original bridge/clock constructors changed'
 for n,h in d['debug_snapshots'].items():assert sha(candidate/n)==h
 assert len(d['debug_snapshots'])==2
 output=work/'production-probes'/receipt.parent.name;output.mkdir(parents=True,exist_ok=True);report=output/'models.json'
 command=[str(tool),'--check-production',str(source.parent/'FireSim.anno.json'),str(candidate/'post-fame-fased-host-outstanding.mlir'),str(report)]
 with (output/'check.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
 actual=load(report);assert actual['passed'];assert len(actual['models'])==(4 if d['target'] in ['chipyard.MempressRocketConfig','chipyard.QuadChannelRocketConfig'] else 2)
 assert all(m['exact_single_model_token_and_counter_body_match'] and m['unique_live_helper_paths'] and m['counter_wrapper_routes_verified'] and m['host_clock_reset_routes_verified'] for m in actual['models'])
 if d['target']=='chipyard.MempressRocketConfig':assert all(m['id_bits']==7 and m['capacity']==(32 if d['settings']['memory'] else 16) for m in actual['models'])
 else:assert all(m['id_bits']==4 and m['capacity']==10 for m in actual['models'])
 rows.append({'receipt':str(receipt),'receipt_sha256':sha(receipt),'source_receipt':str(source),'source_receipt_sha256':sha(source),'snapshot':str(candidate/'post-fame-fased-host-outstanding.mlir'),'snapshot_sha256':sha(candidate/'post-fame-fased-host-outstanding.mlir'),'report':str(report),'report_sha256':sha(report),'tool_sha256':sha(tool),'models':len(actual['models']),'exact_module_body_matches':2*len(actual['models']),'payload_routes':actual['payload_routes'],'wrapper_gate_cases':actual['wrapper_gate_cases'],'original_bridge_and_clock_constructors_preserved':True,'command':command})
 print(receipt.parent.name,len(actual['models']),actual['wrapper_gate_cases'],'verified',flush=True)
assert len(rows)==10 and sum(r['models'] for r in rows)==32
record={'passed':True,'compiler_sha256':compiler['sha256'],'native_builder_sha256':sha(tool),'original_target_profile_cases':len(rows),'actual_independent_models':sum(r['models'] for r in rows),'exact_constructor_replay_module_matches':sum(r['exact_module_body_matches'] for r in rows),'production_payload_routes':sum(r['payload_routes'] for r in rows),'actual_wrapper_gate_cases':sum(r['wrapper_gate_cases'] for r in rows),'normalization':'Compare all operations, operands, types and hardware attributes after normalizing only module identity/model ordinal, parser source locations and a missing versus empty parameter table.','full_multiple_fased_supported':False,'rows':rows}
(work/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))

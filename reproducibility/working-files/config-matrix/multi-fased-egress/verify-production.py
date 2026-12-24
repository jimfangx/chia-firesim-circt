from pathlib import Path
import collections,hashlib,json,subprocess,time
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-egress'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(work/'compiler.json');native=load(work/'native-test.json');assert sha(compiler['path'])==compiler['sha256'];assert sha(native['path'])==native['sha256'];rows=[]
def receipts():
 seen=set()
 while len(seen)<10:
  for p in sorted((work/'validated/progress').glob('*/result.json')):
   if p not in seen:seen.add(p);yield p
  if len(seen)<10:time.sleep(1)
for receipt in receipts():
 d=load(receipt);dram=d['settings']['memory'].startswith(('FCFS','FRFCFS'));expected='multiple FASED DRAM timing pipelines are unsupported' if dram else 'multiple FASED timing pipelines are unsupported';assert d['returncode']==1 and expected in d['stderr_tail'] and d['compiler_sha256']==compiler['sha256'];source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
 for n,h in d['inputs'].items():assert sha(source.parent/n)==h
 candidate=receipt.parent/'candidate';phase='write-egress' if dram else 'response-releaser';snapshot=candidate/f'post-fame-fased-{phase}.mlir';retained=load(candidate/f'post-fame-fased-{phase}-all.json');original=load(source.parent/'FireSim.anno.json')
 def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
 assert not (constructors(original)-constructors(retained)),'source bridge/clock constructors changed'
 for n,h in d['debug_snapshots'].items():assert sha(candidate/n)==h
 assert len(d['debug_snapshots'])==(1 if dram else 2)
 output=work/'production-probes'/receipt.parent.name;output.mkdir(parents=True,exist_ok=True);report=output/'models.json';command=[native['path'],'--check-production',str(source.parent/'FireSim.anno.json'),str(snapshot),str(report)]
 with (output/'check.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
 actual=load(report);count=4 if d['target'] in ['chipyard.MempressRocketConfig','chipyard.QuadChannelRocketConfig'] else 2;assert actual['passed'] and actual['model_count']==count and actual['through_response_releaser']==(not dram);assert actual['source_constructors_preserved'] and actual['translated_models']==0;assert actual['exact_helper_body_matches']==(3 if dram else 4)*count and actual['wrapper_route_matches']==(3 if dram else 4)*count and actual['unique_live_helper_paths']==actual['exact_helper_body_matches']
 if d['target']=='chipyard.MempressRocketConfig':assert all(m['id_bits']==7 and m['id_reuse']==2 for m in actual['models'])
 rows.append({'name':d['name'],'receipt':str(receipt),'receipt_sha256':sha(receipt),'source_receipt':str(source),'source_receipt_sha256':sha(source),'snapshot':str(snapshot),'snapshot_sha256':sha(snapshot),'report':str(report),'report_sha256':sha(report),'models':count,'through_response_releaser':not dram,'exact_helper_body_matches':actual['exact_helper_body_matches'],'wrapper_route_matches':actual['wrapper_route_matches'],'unique_live_helper_paths':actual['unique_live_helper_paths'],'original_bridge_and_clock_constructors_preserved':True,'command':command,'tool_sha256':native['sha256']});print(d['name'],actual,flush=True)
assert len(rows)==10 and sum(r['models'] for r in rows)==32 and sum(r['models'] for r in rows if r['through_response_releaser'])==16
record={'passed':True,'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'original_target_profile_probes':10,'actual_models':32,'response_releaser_models':16,'exact_helper_body_matches':sum(r['exact_helper_body_matches'] for r in rows),'wrapper_route_matches':sum(r['wrapper_route_matches'] for r in rows),'unique_live_helper_paths':sum(r['unique_live_helper_paths'] for r in rows),'scope':'All 32 original models pass independent read buffering, scheduling and write acknowledgements. Sixteen latency-profile models also pass response release; sixteen DDR-profile models stop before combined timing attachment. Both timing paths reject multiple models explicitly. Progress probes are not full simulator successes.','full_multiple_fased_supported':False,'rows':rows};(work/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))

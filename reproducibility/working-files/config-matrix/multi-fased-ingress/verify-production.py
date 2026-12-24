from pathlib import Path
import collections,hashlib,json,subprocess,re,functools,time
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-ingress'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def audit_instance_graph(snapshot,constructors,capacity):
 text=snapshot.read_text();graph={};owner=None
 for line in text.splitlines():
  m=re.match(r'\s*firrtl\.(?:ext)?module\s+@([^\s(]+)',line)
  if m:owner=m[1];graph[owner]=[]
  m=re.search(r'\bfirrtl.instance\s+([^\s]+)\s+@([^\s(]+)',line)
  if m and owner:graph[owner].append((m[1],m[2]))
 top=re.search(r'firrtl.circuit\s+"([^"\n]+)"',text)[1];assert top in graph
 def paths(target):
  active=set()
  @functools.lru_cache(None)
  def visit(name):
   assert name not in active;active.add(name);n=int(name==target)
   for _,child in graph.get(name,[]):n=min(2,n+visit(child))
   active.remove(name);return n
  return visit(top)
 prefix='GGSelectedPrint' if top.startswith('GGSelectedPrint') else 'GG';count=len(constructors)
 for i,key in enumerate(constructors):
  suffix='_'+str(i) if i else '';limit=min(capacity,key['axi4Edge']['maxFlight'])
  helpers=['GGFASEDIngressAWQueue'+str(limit),'GGFASEDIngressAW','GGFASEDIngressWQueue'+str(2*key['axi4Edge']['maxWriteTransfer']),'GGFASEDIngressARQueue4','GGFASEDIngressCredits','GGFASEDIngressOrder'+str(2*limit),'GGFASEDIngressIssue','GGFASEDIngressDeadlock']
  for helper in helpers:assert paths(helper+suffix)==1,(i,helper,'live paths')
  for stage,helper in zip(['AW','WQueue','ARQueue','Credits','Order','Issue'],[helpers[j] for j in [1,2,3,4,5,6]]):
   wrapper=prefix+'FASEDIngress'+stage+'Wrapper'+('_'+str(i) if i+1<count else '')
   assert [(name,child) for name,child in graph[wrapper] if name!='sim']==[({'AW':'ingressAW','WQueue':'wQueue','ARQueue':'arQueue','Credits':'ingressCredits','Order':'xactionOrder','Issue':'ingressIssue'}[stage],helper+suffix)],(wrapper,graph[wrapper])
 return {'models':count,'unique_live_helper_paths':8*count,'own_helper_instance_references':6*count}
compiler=load(work/'compiler.json');native=load(work/'native-test.json');tool=Path(native['path']);assert sha(tool)==native['sha256'];assert sha(compiler['path'])==compiler['sha256'];rows=[]
def progress_receipts():
 seen=set()
 while len(seen)<10:
  for receipt in sorted((work/'progress').glob('*/result.json')):
   if receipt not in seen:seen.add(receipt);yield receipt
  if len(seen)<10:time.sleep(1)
for receipt in progress_receipts():
 d=load(receipt);assert d['compiler_sha256']==compiler['sha256'] and d['returncode']==1 and 'multiple FASED read-response pipelines are unsupported' in d['stderr_tail']
 source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
 for n,h in d['inputs'].items():assert sha(source.parent/n)==h
 candidate=receipt.parent/'candidate';original=load(source.parent/'FireSim.anno.json');retained=load(candidate/'post-fame-fased-ingress-deadlock-all.json')
 def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
 assert not (constructors(original)-constructors(retained)),'original bridge/clock constructor changed'
 for n,h in d['debug_snapshots'].items():assert sha(candidate/n)==h
 assert len(d['debug_snapshots'])==1
 output=work/'production-probes'/receipt.parent.name;output.mkdir(parents=True,exist_ok=True);report=output/'models.json'
 command=[str(tool),'--check-production',str(source.parent/'FireSim.anno.json'),str(candidate/'post-fame-fased-ingress-deadlock.mlir'),str(report)]
 with (output/'check.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
 actual=load(report);assert actual['passed'];
 constructors_ordered=[a['widgetConstructorKey'] for a in retained if a.get('class')=='firesim.lib.bridgeutils.BridgeIOAnnotation' and a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];graph_audit=audit_instance_graph(candidate/'post-fame-fased-ingress-deadlock.mlir',constructors_ordered,32 if d['settings']['memory'].startswith('FRFCFS64') or d['settings']['memory']=='LBP32R32W' else 16);actual['instance_graph_audit']=graph_audit;
 assert actual['models']==(4 if d['target'] in ['chipyard.MempressRocketConfig','chipyard.QuadChannelRocketConfig'] else 2)
 assert actual['source_constructors_preserved'];assert actual['exact_helper_body_matches']==8*actual['models'];assert actual['wrapper_route_matches']==6*actual['models']
 rows.append({'receipt':str(receipt),'receipt_sha256':sha(receipt),'source_receipt':str(source),'source_receipt_sha256':sha(source),'snapshot':str(candidate/'post-fame-fased-ingress-deadlock.mlir'),'snapshot_sha256':sha(candidate/'post-fame-fased-ingress-deadlock.mlir'),'report':str(report),'report_sha256':sha(report),'tool_sha256':sha(tool),'models':actual['models'],'exact_module_body_matches':actual['exact_helper_body_matches'],'wrapper_route_matches':actual['wrapper_route_matches'],'deadlock_context_paths_verified':True,'unique_live_helper_paths_verified':True,'instance_graph_audit':graph_audit,'original_bridge_and_clock_constructors_preserved':True,'command':command})
 print(receipt.parent.name,actual,flush=True)
assert len(rows)==10 and sum(r['models'] for r in rows)==32
record={'passed':True,'compiler_sha256':compiler['sha256'],'native_builder_sha256':sha(tool),'original_target_profile_cases':len(rows),'actual_independent_models':sum(r['models'] for r in rows),'exact_constructor_replay_module_matches':sum(r['exact_module_body_matches'] for r in rows),'wrapper_route_matches':sum(r['wrapper_route_matches'] for r in rows),'deadlock_context_paths_verified':32,'unique_live_helper_paths_verified':True,'normalization':'Module/model names, parser locations, missing versus empty parameters; aggregate connections expanded into oriented leaves for wrapper-route comparison. Hardware helper bodies otherwise match exactly.','full_multiple_fased_supported':False,'rows':rows}
(work/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))

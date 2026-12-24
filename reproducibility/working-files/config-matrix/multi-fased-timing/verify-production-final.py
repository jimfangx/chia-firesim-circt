from pathlib import Path
import collections,hashlib,json,re,subprocess,time
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-timing'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(work/'compiler.json');native=load(work/'native-test.json');egress=load(root/'.local/config-matrix/multi-fased-egress/native-test.json');assert sha(compiler['path'])==compiler['sha256'] and sha(native['path'])==native['sha256'] and sha(egress['path'])==egress['sha256'];rows=[]
def receipts():
 seen=set()
 while len(seen)<10:
  for p in sorted((work/'validated/progress').glob('*/result.json')):
   if p not in seen:seen.add(p);yield p
  if len(seen)<10:time.sleep(1)
def module_graph(text):
 modules={};current=None
 for line in text.splitlines():
  if m:=re.match(r'\s*firrtl.module\s+@([^ (]+)',line):current=m[1];modules[current]=[]
  if m:=re.search(r'firrtl.instance\s+([^\s]+)\s+@([^\s(]+)',line):
   assert current;modules[current].append((m[1],m[2]))
 return modules
for receipt in receipts():
 d=load(receipt);dram=d['settings']['memory'].startswith(('FCFS','FRFCFS'));expected='multiple FASED DRAM timing pipelines are unsupported' if dram else 'multiple FASED request-limit MMIO attachments are unsupported';assert d['returncode']==1 and expected in d['stderr_tail'] and d['compiler_sha256']==compiler['sha256'];source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
 for n,h in d['inputs'].items():assert sha(source.parent/n)==h
 candidate=receipt.parent/'candidate';phase='write-egress' if dram else 'read-admission';snapshot=candidate/f'post-fame-fased-{phase}.mlir';retained=load(candidate/f'post-fame-fased-{phase}-all.json');original=load(source.parent/'FireSim.anno.json')
 def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
 assert not (constructors(original)-constructors(retained)),'source bridge/clock constructors changed'
 for n,h in d['debug_snapshots'].items():assert sha(candidate/n)==h
 assert len(d['debug_snapshots'])==(1 if dram else 2)
 output=work/'final-production-probes'/receipt.parent.name;output.mkdir(parents=True,exist_ok=True);report=output/'models.json';tool=egress if dram else native;command=[tool['path'],'--check-production',str(source.parent/'FireSim.anno.json'),str(snapshot),str(report)]
 with (output/'check.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
 actual=load(report);count=4 if d['target'] in ['chipyard.MempressRocketConfig','chipyard.QuadChannelRocketConfig'] else 2;assert actual['passed'] and actual['model_count']==count and actual['source_constructors_preserved']
 if not dram:
  assert actual['exact_helper_body_matches']==6*count and actual['wrapper_route_matches']==8*count and actual['response_feedback_paths']==2*count and actual['unique_live_helper_paths']==6*count
  text=snapshot.read_text();graph=module_graph(text);top=re.search(r'firrtl.circuit "([^"]+)"',text)[1]
  # Validate symbols in addition to the native leaf-driver/wrapper audit.
  selected=top.startswith('GGSelectedPrint');prefix='GG'+('SelectedPrint' if selected else '')+'FASED'
  stems={'TimingCycle':'GGFASEDTimingCycle','ReadLatency':'GGFASEDReadLatency10','WriteLatency':'GGFASEDWriteLatency10','TimingAWQueue':'GGFASEDTimingAWQueue10','WritePairing':'GGFASEDWritePairing','ReadAdmission':'GGFASEDReadAdmission'}
  for i in range(count):
   for stem,helper in stems.items():
    symbol=helper+(f'_{i}' if i else '');wrapper=prefix+stem+'Wrapper'+(f'_{i}' if i+1<count else '');assert [ref for name,ref in graph[wrapper] if name!='sim']==[symbol],(wrapper,graph[wrapper],symbol)
    memo={};active=set()
    def visit(name):
     if name in memo:return memo[name]
     assert name not in active;active.add(name);total=int(name==symbol)+sum(visit(ref) for _,ref in graph.get(name,[]));active.remove(name);memo[name]=total;return total
    assert visit(top)==1,(top,symbol)
 else:assert actual['exact_helper_body_matches']==3*count and actual['wrapper_route_matches']==3*count
 rows.append({'name':d['name'],'receipt':str(receipt),'receipt_sha256':sha(receipt),'source_receipt':str(source),'source_receipt_sha256':sha(source),'snapshot':str(snapshot),'snapshot_sha256':sha(snapshot),'report':str(report),'report_sha256':sha(report),'models':count,'through_latency_timing':not dram,'exact_helper_body_matches':actual['exact_helper_body_matches'],'wrapper_route_matches':actual['wrapper_route_matches'],'feedback_paths':actual.get('response_feedback_paths',0),'unique_live_timing_helper_paths':0 if dram else 6*count,'original_bridge_and_clock_constructors_preserved':True,'command':command,'tool_sha256':tool['sha256']});print(d['name'],actual,flush=True)
assert len(rows)==10 and sum(r['models'] for r in rows)==32 and sum(r['models'] for r in rows if r['through_latency_timing'])==16
record={'passed':True,'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'original_target_profile_probes':10,'actual_models':32,'latency_timing_models':16,'latency_exact_helper_body_matches':sum(r['exact_helper_body_matches'] for r in rows if r['through_latency_timing']),'latency_wrapper_route_matches':sum(r['wrapper_route_matches'] for r in rows if r['through_latency_timing']),'latency_response_feedback_paths':sum(r['feedback_paths'] for r in rows),'unique_live_timing_helper_paths':sum(r['unique_live_timing_helper_paths'] for r in rows),'scope':'Sixteen original latency-profile models pass all eight independent native timing stages and stop atomically before request-limit MMIO attachment. Sixteen DDR-profile models retain the prior explicit combined timing guard. Partial runs, not complete multi-model simulator successes. DDR egress is checked with the previous immutable egress oracle; all timing checks use this milestone builder.','full_multiple_fased_supported':False,'rows':rows};(work/'production-verification-final.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))

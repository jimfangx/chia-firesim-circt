from pathlib import Path
import json,hashlib,re
b=Path('.local/config-matrix');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
find=lambda folder: next((p,json.loads(p.read_text())) for p in (b/folder/'rows').glob('*/result.json') if (lambda d:d['target']=='chipyard.ClusteredRocketConfig' and d['platform']=='u250' and all(v=='' for k,v in d['settings'].items() if k!='nic_mode'))(json.loads(p.read_text())))
p,d=find('cluster-trace-v2-native');q,old=find('cluster-trace-native');assert d['status']==old['status']=='compiled';assert d['compiler_sha256']==old['compiler_sha256']
pattern=re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|\\\S+|[A-Za-z_$][A-Za-z0-9_$]*|\d+|\S')
def tokens(p):
 h=hashlib.sha256()
 for m in pattern.finditer(p.read_text()):
  s=m.group()
  if not s.startswith(('//','/*')):h.update(s.encode());h.update(b'\0')
 return h.hexdigest()
sv=p.parent/'candidate/FireSim-generated.sv';prior=q.parent/'candidate/FireSim-generated.sv';token_sha=tokens(sv);prior_token_sha=tokens(prior);print('Clustered v1/v2 token hashes:', token_sha, prior_token_sha, flush=True)
i=Path(d['input_dir']);before=b/'baseline-cached-u250/inputs/dae2fcc9760b1bc0afcd4b537c53b72c31df215f817a2671d43cb5df8ebe3c74'
bridges=lambda directory:[x for x in json.loads((directory/'FireSim.frontend.anno.json').read_text()) if x.get('class','').endswith('.BridgeAnnotation')]
a=bridges(i);z=bridges(before);assert a==z;assert len(a)==14
f=(i/'FireSim.fir').read_text();wiring={}
for field in ['clock','reset','trace']:
 ids=re.findall(r'connect tio\.traces\.`(\d+)`\.'+field+r',',f);assert sorted(map(int,ids))==list(range(8)),(field,ids);wiring[field]=8
clocks=[x for x in json.loads((p.parent/'candidate/post-bridge-clocks-all.json').read_text()) if x.get('class','').endswith('.BridgeIOAnnotation') and x.get('widgetClass','').endswith('TracerVBridgeModule')];assert len(clocks)==8;expected={'divisor':2,'multiplier':1,'name':'uart_clock,clock_500.0MHz'};assert all(x['clockInfo']==expected for x in clocks)
for name,h in d['products'].items():assert sha(p.parent/'candidate'/name)==h,name
for name,h in d['inputs'].items():assert sha(i/name)==h,name
v={'named_target':d['target'],'receipt':str(p.resolve()),'receipt_sha256':sha(p),'compiler_sha256':d['compiler_sha256'],'frontend_sha256':d['frontend_sha256'],'source_sha256':sha(Path('generators/testchipip/src/main/scala/cosim/TraceIO.scala')),'original_bridge_annotations_unchanged':len(a),'trace_fields_connected':wiring,'trace_bridge_clocks':expected,'verified_products':len(d['products']),'v1_v2_sv_code_identical':token_sha==prior_token_sha,'v1_note':'Distinct frontend; bore signal names and wiring differ. V1 matrix is separately scoped and not credited as V2 matrix coverage.','sv_token_sha256':token_sha,'v1_reference':str(q.resolve()),'v1_reference_receipt_sha256':sha(q),'flat_regressions':'regression-verification.json','goal_complete':False,'full_matrix_complete':False}
(b/'cluster-trace/v2/named-verification.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v,indent=2))

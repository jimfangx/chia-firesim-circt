from pathlib import Path
import collections,copy,hashlib,json,xml.etree.ElementTree as E
out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
record=json.loads((out/'xml-result.json').read_text());assert record['returncode']==0 and all(D(f)==h for f,h in record['input_sha256'].items())
root=E.parse(out/'hls.xml').getroot()
def analyze(root):
 modules=root.findall('.//module');assert len(modules)==1 and modules[0].get('name')=='$root';module=modules[0]
 parent={v.get('name'):v.get('name') for v in module.findall('var')}
 def find(n):
  assert n in parent,n
  while parent[n]!=n:parent[n]=parent[parent[n]];n=parent[n]
  return n
 def union(a,b):parent[find(b)]=find(a)
 for e in module.findall('.//assignalias'):
  assert len(e)==2 and all(c.tag=='varref' for c in e)
  union(e[0].get('name'),e[1].get('name'))
 inputs={find(v.get('name')):v.get('name') for v in module.findall('var') if v.get('dir')=='input'}
 outputs={v.get('name') for v in module.findall('var') if v.get('dir')=='output'}
 assert set(inputs.values())=={'ap_clk','ap_rst','ap_start','x','y'} and outputs=={'ap_done','ap_idle','ap_ready','ap_return'}
 def refs(e):return {find(v.get('name')) for v in e.iter('varref')}
 state=set();events=[]
 for e in module.findall('.//always'):
  sensitivity=e.find('sentree')
  if sensitivity is None:continue
  assert len(sensitivity)==1 and sensitivity[0].tag=='senitem' and sensitivity[0].get('edgeType')=='POS'
  assert refs(sensitivity)=={find('ap_clk')}
  events.append({'location':e.get('loc'),'edge':'posedge','clock':'ap_clk'})
  assignments=list(e.iter('assigndly'));assert assignments and not list(e.iter('assign'))
  for a in assignments:assert len(a)==2 and a[1].tag=='varref';state.add(find(a[1].get('name')))
 assert len(events)==5 and len(state)==5
 graph=collections.defaultdict(set);statements=[]
 def walk(e,control=frozenset()):
  if e.tag in ['varscope','assignalias','sentree','initial']:return
  if e.tag=='always' and e.find('sentree') is not None:return
  if e.tag in ['contassign','assign']:
   assert len(e)==2 and e[1].tag=='varref';dest=find(e[1].get('name'));assert dest not in state
   dependencies=refs(e[0])|set(control);graph[dest].update(dependencies);statements.append({'target':dest,'dependencies':sorted(dependencies),'location':e.get('loc')});return
  if e.tag=='if':
   assert len(e) in [2,3]
   for child in list(e)[1:]:walk(child,control|refs(e[0]))
   return
  if e.tag=='case':
   for child in list(e)[1:]:assert child.tag=='caseitem';walk(child,control|refs(e[0]))
   return
  if e.tag=='caseitem':
   for child in e:
    if child.tag!='const':walk(child,control)
   return
  assert e.tag in ['topscope','scope','always','begin'],e.tag
  for child in e:walk(child,control)
 walk(module.find('topscope'))
 constants={find(v.get('name')) for v in module.findall('var') if v.find('const') is not None}
 def cone(n,active):
  if n in inputs:return {inputs[n]}
  if n in state or n in constants:return set()
  assert n not in active,('combinational cycle',n)
  assert n in graph,('undriven dependency',n)
  result=set()
  for child in graph[n]:result|=cone(child,active|{n})
  return result
 dependencies={n:sorted(cone(find(n),set())) for n in sorted(outputs)}
 return {'output_dependencies':dependencies,'clock_events':events,'clocked_state_roots':sorted(state),'combinational_assignments':statements}
analysis=analyze(root)
expected={'ap_done':['ap_start','y'],'ap_idle':['ap_start'],'ap_ready':['ap_start','y'],'ap_return':['x']}
assert analysis['output_dependencies']==expected,analysis['output_dependencies']
# A real source-graph mutation must change the computed paths; the analyzer
# must not merely reproduce the expected contract independent of its input.
mutated=copy.deepcopy(root);candidate=next(e for e in mutated.findall('.//contassign') if len(e)==2 and e[1].tag=='varref' and e[1].get('name')=='ap_idle');candidate.remove(candidate[0]);candidate.insert(0,E.Element('const',{'name':"1'h0",'dtype_id':'1'}));fault=analyze(mutated);assert fault['output_dependencies']['ap_idle']==[] and fault['output_dependencies']!=expected
files={Path(f).name:h for f,h in record['input_sha256'].items() if f.endswith('.v')};assert len(files)==2
# Proposed complete-file source identity. A production installer must validate
# both retained files, including the helper; the current installer supports
# exactly one file and cannot yet install this contract.
bundle=b''.join(n.encode()+b'\0'+files[n].encode()+b'\n' for n in sorted(files));bundle_sha=hashlib.sha256(bundle).hexdigest()
ports=[('ap_clk','input','Clock',1),('ap_rst','input','UInt',1),('ap_start','input','UInt',1),('ap_done','output','UInt',1),('ap_idle','output','UInt',1),('ap_ready','output','UInt',1),('x','input','UInt',32),('y','input','UInt',32),('ap_return','output','UInt',32)]
contract={'schema':1,'modules':[{'defname':'HLSGCDAccelBlackBox','source_sha256':bundle_sha,'source_files':[{'name':n,'sha256':files[n]} for n in sorted(files)],'ports':[dict(zip(['name','direction','type','width'],p)) for p in ports],'parameters':[],'outputs':[{'port':n,'ranges':[{'lo':0,'width':32 if n=='ap_return' else 1,'inputs':values}]} for n,values in expected.items()]}]}
(out/'proposed-contract.json').write_text(json.dumps(contract,indent=2)+'\n')
result={'status':'passed','source_graph':analysis,'negative_control':{'constant_idle_output_computed_dependencies':fault['output_dependencies']['ap_idle'],'different_from_original':True},'source_files':files,'proposed_bundle_sha256':bundle_sha,'input_sha256':dict(record['input_sha256'],**{str(out/'hls.xml'):D(out/'hls.xml'),str(Path(__file__)):D(Path(__file__))}),'scope':'Source-specific combinational port-cone analysis of flattened original top/helper Verilator AST. All combinational assignments include data and branch-condition dependencies; aliases unified; only five proven positive-clock state variables cut. Original synchronous reset and direct x-to-return / start-to-idle paths retained. Faulted idle AST must compute a different cone. Proposed full-source contract is not installed or native/RTL-protocol validated yet.','full_matrix_complete':False}
(out/'source-graph-verification.json').write_text(json.dumps(result,indent=2)+'\n');print('Actual vendor HLS graph verified',expected,'five positive-clock state roots; multi-file installer/native protocol validation pending',flush=True)

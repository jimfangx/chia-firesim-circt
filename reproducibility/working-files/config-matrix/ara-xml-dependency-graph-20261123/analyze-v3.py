from pathlib import Path
import json,hashlib,xml.etree.ElementTree as ET,collections
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';parent=base/'ara-source-closure-audit-20261122';out=Path(__file__).resolve().parent;source=parent/'AraBlackbox.source-original-flags.xml';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());receipt=load(parent/'xml-original-flags-verification.json');assert receipt['returncode']==0 and D(source)==receipt['xml_sha256'];pins={str(p):D(p) for p in [Path(__file__),source,parent/'xml-original-flags-verification.json']};variables={};aliases=[];processes=[];types={};stack=[];statement_tags=collections.Counter();other_scope_tags=collections.Counter();constants=set()
def targets(e):
 if e.tag=='varref':return {e.get('name')}
 if e.tag in ['sel','arraysel']:return targets(e[0])
 if e.tag=='concat':return set().union(*(targets(c) for c in e))
 raise ValueError(('unsupported assignment destination',ET.tostring(e,encoding='unicode')[:1000]))
def refs(e):return {v.get('name') for v in e.iter('varref')}
def process(e):
 clock=[]
 if e.tag=='always':
  sensitivities=e.findall('sentree');assert len(sensitivities)<=1
  if sensitivities:
   for event in sensitivities[0]:
    assert event.tag=='senitem' and event.get('edgeType') in ['POS','NEG'];assert len(event)==1 and event[0].tag=='varref';clock.append((event.get('edgeType'),event[0].get('name')))
 assignments=[a for a in e.iter() if a.tag in ['assign','assigndly','contassign']];dest=set()
 for a in assignments:assert len(a)==2;dest|=targets(a[1]);statement_tags[a.tag]+=1
 processes.append(dict(kind=e.tag,location=e.get('loc'),clock=clock,targets=sorted(dest),reads=sorted(refs(e)),assignment_count=len(assignments)))
for event,e in ET.iterparse(source,events=('start','end')):
 if event=='start':stack.append(e);continue
 p=stack[-2] if len(stack)>1 else None
 if e.tag=='var' and p is not None and p.tag in ['module','package']:
  name=e.get('name');name=(p.get('name')+'::'+name) if p.tag=='package' else name;assert name and name not in variables,name;variables[name]=dict(e.attrib);variables[name]['name']=name
  if e.find('const') is not None or (e.find('initarray') is not None and not list(e.iter('varref'))):constants.add(name)
  p.remove(e);e.clear()
 elif p is not None and p.tag=='scope':
  if e.tag=='assignalias':
   assert len(e)==2 and all(x.tag=='varref' for x in e);aliases.append((e[0].get('name'),e[1].get('name')))
  elif e.tag in ['always','initial','contassign']:process(e)
  else:assert e.tag in ['varscope','scope'],e.tag;other_scope_tags[e.tag]+=1
  p.remove(e);e.clear()
 elif p is not None and p.tag=='typetable':
  key=e.get('id');assert key and key not in types;types[key]=ET.tostring(e,encoding='unicode');p.remove(e);e.clear()
 stack.pop()
(out/'raw-extraction-v3.json').write_text(json.dumps(dict(input_sha256=pins,variables=variables,aliases=aliases,processes=processes,types=types,constants=sorted(constants),assignment_counts=dict(statement_tags)))+'\n')
parent_map={n:n for n in variables}
package_names=collections.defaultdict(list)
for n in variables:
 if '::' in n:package_names[n.split('::',1)[1]].append(n)
def find(n):
 if n not in parent_map:
  candidates=package_names[n];assert len(candidates)==1,('undeclared or ambiguous reference',n,candidates);n=candidates[0]
 while parent_map[n]!=n:parent_map[n]=parent_map[parent_map[n]];n=parent_map[n]
 return n
def union(a,b):parent_map[find(b)]=find(a)
for a,b in aliases:union(a,b)
ports=[v for v in variables.values() if v.get('dir')];inputs=[p['name'] for p in ports if p['dir']=='input'];outputs=[p['name'] for p in ports if p['dir']=='output'];graph=collections.defaultdict(set);state=set();clocks=collections.Counter();clock_details=[];comb=0;initials=0
for p in processes:
 dest={find(n) for n in p['targets']};reads={find(n) for n in p['reads']}
 if p['clock']:
  events=tuple((edge,find(name)) for edge,name in p['clock']);clocks[str(events)]+=1;state|=dest;clock_details.append(dict(location=p['location'],events=events,targets=sorted(dest)))
 else:
  for target in dest:graph[target]|=reads
  comb+=p['kind']!='initial';initials+=p['kind']=='initial'
constant_roots={find(n) for n in constants};input_roots={find(n) for n in inputs};roots={find(n) for n in variables};unknown=sorted(roots-set(graph)-state-constant_roots-input_roots);symbols=inputs+['UNDRIVEN:'+n for n in unknown];seeds=collections.defaultdict(int)
for i,n in enumerate(symbols):seeds[find(n if not n.startswith('UNDRIVEN:') else n[len('UNDRIVEN:'):])]|=1<<i
reverse=collections.defaultdict(set)
for target,reads in graph.items():
 for n in reads:reverse[n].add(target)
masks=dict(seeds);queue=collections.deque(seeds);updates=0
while queue:
 n=queue.popleft();bits=masks[n]
 for consumer in reverse[n]:
  previous=masks.get(consumer,0);combined=previous|bits
  if combined!=previous:masks[consumer]=combined;queue.append(consumer);updates+=1
paths={n:[symbols[i] for i in range(len(symbols)) if masks.get(find(n),0)&(1<<i)] for n in outputs};direct_events=all(n in {find('clk_i'),find('rst_ni')} for p in processes for _,n in [(edge,find(name)) for edge,name in p['clock']]);unknown_outputs={n:values for n,values in paths.items() if any(v.startswith('UNDRIVEN:') for v in values)}
# This diagnostic overapproximation includes every variable read anywhere in
# a procedure for every destination written there. Thus branch, loop, early
# exit, dynamic index and overlapping packed writes cannot drop a dependency.
# Clock cuts are only candidates until all event identities are verified.
assert all(D(p)==h for p,h in pins.items());record=dict(status='computed_conservative_Ara_whole_procedure_input_dependency_diagnostic',input_sha256=pins,variables=len(variables),aliases=len(aliases),processes=len(processes),combinational_processes=comb,initial_processes=initials,assignment_counts=dict(statement_tags),event_identities=dict(clocks),all_events_direct_primary_clock_or_reset=direct_events,clocked_variable_roots=len(state),combinational_variable_roots=len(graph),unwritten_noninput_nonconstant_roots=unknown,output_dependencies=paths,outputs_with_undriven_roots=unknown_outputs,closure_updates=updates,scope='Complete original Verilator XML. All full-variable aliases unified; every procedure destination conservatively depends on every variable referenced anywhere in that procedure, including assignment addresses/guards/loop control/early-exit paths. Clocked procedures only recorded as candidate storage cuts pending event identity proof. Mixed clocked/combinational variables retain all combinational reads. No exact bit dependency, no canonical contract, no source replacement, native compilation or runtime pass inferred.',full_matrix_complete=False);(out/'diagnostic.json').write_text(json.dumps(record,indent=2)+'\n');(out/'processes.json').write_text(json.dumps(processes)+'\n');(out/'variables.json').write_text(json.dumps(variables)+'\n');(out/'aliases.json').write_text(json.dumps(aliases)+'\n');(out/'types.json').write_text(json.dumps(types)+'\n');print(record['status'],'variables',len(variables),'procedures',len(processes),'events',dict(clocks),'unknown outputs',len(unknown_outputs),flush=True);print(json.dumps(paths,indent=2),flush=True)

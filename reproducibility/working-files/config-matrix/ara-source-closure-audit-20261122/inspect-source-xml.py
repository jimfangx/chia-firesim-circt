from pathlib import Path
import json,hashlib,xml.etree.ElementTree as ET,collections
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;source=out/'AraBlackbox.source-original-flags.xml';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();proof=json.loads((out/'xml-original-flags-verification.json').read_text());assert proof['status']=='passed_original_Ara_full_Verilator_RTL_elaboration';pins={str(p):D(p) for p in [Path(__file__),source,out/'xml-original-flags-verification.json']};assert all(D(p)==h for p,h in proof['input_sha256'].items());stack=[];modules=[];current=None;alltags=collections.Counter();childtags=collections.Counter();examples={};instances=[];always=collections.Counter();refs=collections.Counter();ports=[]
for event,element in ET.iterparse(source,events=('start','end')):
 if event=='start':
  stack.append(element);alltags[element.tag]+=1
  if element.tag=='module':current=dict(element.attrib);modules.append(current)
  continue
 if len(stack)>1 and stack[-2].tag=='module':
  if current.get('topModule')=='1':
   childtags[element.tag]+=1
   if element.tag=='var' and element.get('dir'):ports.append(dict(element.attrib))
   if element.tag=='instance':instances.append(ET.tostring(element,encoding='unicode')[:4000])
   if element.tag=='always':
    sensitivity=[e.get('edgeType') for e in element.iter('senitem')];always[','.join(sensitivity) or '(none)']+=1
   if element.tag not in examples:examples[element.tag]=ET.tostring(element,encoding='unicode')[:5000]
   for e in element.iter('varref'):refs[e.get('name')]+=1
  stack[-2].remove(element);element.clear()
 stack.pop()
assert all(D(p)==h for p,h in pins.items());record=dict(status='inspected_original_complete_Ara_XML_for_dependency_analysis_only',input_sha256=pins,modules=modules,top_ports=ports,top_direct_children=dict(childtags),always_sensitivity=dict(always),residual_instances=instances,top_child_examples=examples,AST_tags=dict(alltags),most_referenced_vars=refs.most_common(30),scope='Schema and residual-instance inspection of complete original elaborated Ara source. No combinational contract, native compilation, packaging, target pass or dependency proof inferred.',full_matrix_complete=False);(out/'XML-schema-inspection.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status']);print('top children',dict(childtags));print('always',dict(always));print('residual instances',instances[:4]);print('AST assignment tags',{k:v for k,v in alltags.items() if any(t in k for t in ['assign','scope','task','func','call'])})

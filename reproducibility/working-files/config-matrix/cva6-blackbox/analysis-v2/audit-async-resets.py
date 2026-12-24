from pathlib import Path
import datetime,hashlib,json,sys,copy
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path('.local/config-matrix/cva6-blackbox/analysis-v2').resolve()));from dependencies import Analyzer
sys.setrecursionlimit(20000);work=Path('.local/config-matrix/cva6-blackbox/analysis-v2');source=work/'exact-normalized.xml';a=Analyzer(source)
original_expression=a.expression
def expression(node,start=0,size=None):
 if node.tag in ['initarray','inititem']:return a.merge(expression(c) for c in node)
 return original_expression(node,start,size)
a.expression=expression
rows=[];blocks=0;positive_only=0
for block in a.scope:
 if block.tag!='always':continue
 events=list(block.find('sentree')) if block.find('sentree') is not None else []
 resets=[v for event in events if event.attrib.get('edgeType')=='NEG' for v in event]
 if not resets:
  if any(x.attrib.get('edgeType')=='POS' for x in events):positive_only+=1
  continue
 blocks+=1;env={a.canon(v.attrib['name']):0 for reset in resets for v in reset.iter('varref')}
 assert env
 def evaluate(node):
  value=a.evaluate(node,env)
  if value is not None:return value
  values=[evaluate(c) for c in node]
  if node.tag in ['logand','and'] and 0 in values:return 0
  if node.tag=='logor' and any(v is not None and v!=0 for v in values):return 1
  if None in values:return None
  if node.tag=='lognot':return int(not values[0])
  if node.tag=='logand':return int(all(values))
  if node.tag=='logor':return int(any(values))
  if node.tag=='and':return values[0]&values[1]
  if node.tag=='or':return values[0]|values[1]
  return None
 def simplify(node):
  if node.tag=='cond':
   cond,yes,no=list(node);value=evaluate(cond)
   if value is not None:return simplify(yes if value else no)
  value=evaluate(node)
  if value is not None and 'dtype_id' in node.attrib:
   width=a.width(node);return ET.Element('const',dtype_id=node.attrib['dtype_id'],name=f"{width}'h{value&((1<<width)-1):x}")
  result=copy.copy(node);result[:]=[simplify(c) for c in node]
  return result
 def visit(node):
  if node.tag=='if':
   cond,*branches=list(node);value=evaluate(cond)
   if value is None:
    for branch in branches:visit(branch)
   elif value and branches:visit(branches[0])
   elif not value and len(branches)>1:visit(branches[1])
   return
  if node.tag in ['assign','assigndly']:
   rhs,lhs=list(node);deps,unknown=a.expression(simplify(rhs))
   rows.append(dict(destination=a.lvalue(lhs),inputs=sorted(deps),blockers=sorted(unknown),location=node.attrib.get('loc')))
   return
  for child in node:
   if child.tag!='sentree':visit(child)
 visit(block)
unsafe=[r for r in rows if r['blockers'] or set(r['inputs'])-{'rst_ni'}]
record=dict(passed=not unsafe,asynchronous_blocks=blocks,positive_edge_only_blocks=positive_only,reset_assignments=len(rows),unsafe=unsafe,rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='Visit each negative-edge-reset process with reset controls asserted. Require every reachable reset RHS to have no unresolved or non-reset external input dependency. Other branches remain conservatively joined when the condition cannot be evaluated. This supplements the scoped exploratory graph; it is not a generic SystemVerilog proof.',sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source,work/'dependencies.py',Path(__file__)]})
(work/'async-reset-audit.json').write_text(json.dumps(record,indent=2)+'\n');print(record['passed'],blocks,len(rows),len(unsafe));print(json.dumps(unsafe[:10],indent=2))

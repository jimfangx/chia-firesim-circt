from pathlib import Path
import xml.etree.ElementTree as E
from collections import Counter
import json
out=Path(__file__).resolve().parent;p=out/'old-full.xml';wanted={'BoomCore','Rob','DecodeUnit','FAMETop','GGFAMEPipeWrapper','BoomTile','LSU'};report={}
for event,node in E.iterparse(p,events=['end']):
 if node.tag=='module':
  name=node.get('origName')
  if name in wanted:
   counts=Counter(x.tag for x in node.iter());examples={}
   for tag in ['always','initial','instance','assign','assigndly','case','caseitem','senstree','var']:
    child=next(iter(node.iter(tag)),None)
    if child is not None:examples[tag]=E.tostring(child,encoding='unicode')[:5000]
   report[name]={'xml_name':node.get('name'),'direct_tags':dict(Counter(x.tag for x in node)),'all_tags':dict(counts),'examples':examples}
  node.clear()
 elif node.tag=='typetable':
  report['types']={'counts':dict(Counter(x.tag for x in node)),'examples':[E.tostring(x,encoding='unicode')[:1000] for x in node if x.tag!='basicdtype'][:12]};node.clear()
(out/'old-schema.json').write_text(json.dumps(report,indent=2)+'\n');print({n:v.get('direct_tags',v.get('counts')) for n,v in report.items()},flush=True)

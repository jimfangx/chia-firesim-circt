from pathlib import Path
import datetime,hashlib,importlib.util,json,sys
base=Path(__file__).resolve().parent;work=base.parent;sys.setrecursionlimit(20000)
spec=importlib.util.spec_from_file_location('analyzer_v2',base/'dependencies.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
a=mod.Analyzer(work/'normalized.xml');rows=[]
for name,node in a.variables.items():
 if node.attrib.get('dir')!='output':continue
 inputs,blockers=a.variable(a.canon(name),0,a.width(node));rows.append(dict(port=name,width=a.width(node),inputs=sorted(inputs),blockers=sorted(blockers)));print(name,len(blockers),flush=True)
bits=[]
for i in range(368):
 inputs,blockers=a.variable(a.canon('trace_o'),i,1);bits.append(dict(lsb=i,width=1,inputs=sorted(inputs),blockers=sorted(blockers)))
ranges=[]
for bit in bits:
 if ranges and ranges[-1]['inputs']==bit['inputs'] and ranges[-1]['blockers']==bit['blockers']:ranges[-1]['width']+=1
 else:ranges.append(dict(bit))
contract=json.loads((work/'typed-contract.json').read_text());expected={r['port']:r for r in contract['modules'][0]['outputs']};differences=[]
for row in rows:
 old=sorted({p for part in expected[row['port']]['ranges'] for p in part['inputs']})
 if old!=row['inputs'] or row['blockers']:differences.append(dict(port=row['port'],previous=old,current=row))
oldRanges=[dict(lsb=p['lo'],width=p['width'],inputs=p['inputs'],blockers=[]) for p in expected['trace_o']['ranges']]
if ranges!=oldRanges:differences.append(dict(port='trace_o selected ranges',previous=oldRanges,current=ranges))
record=dict(passed=not differences and not a.unknown_lvalues,exploratory=True,source_outputs=len(rows),outputs=rows,trace_ranges=ranges,unknown_lvalues=dict(a.unknown_lvalues),differences=differences,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [work/'normalized.xml',work/'typed-contract.json',base/'dependencies.py',Path(__file__)]})
(base/'cva6-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['passed'],len(differences),dict(a.unknown_lvalues),flush=True)

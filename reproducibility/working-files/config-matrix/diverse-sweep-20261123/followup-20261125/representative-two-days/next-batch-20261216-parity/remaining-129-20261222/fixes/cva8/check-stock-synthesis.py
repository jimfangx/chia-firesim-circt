from pathlib import Path
import datetime,hashlib,json,os,re,subprocess,sys,importlib.util
base=Path('/scratch/jfx/fsim-circt/.local/config-matrix/cva6-blackbox/analysis-v2');work=Path('/scratch/jfx/fsim-circt/.local/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/cva8');out=work/'synthesis-json';out.mkdir(exist_ok=True)
native=work/'fame-probe/native.sv';text=native.read_text();match=re.search(r'CVA6CoreBlackbox #\((.*?)\) cpu \(',text,re.S);assert match
literals=dict(re.findall(r'\.(\w+)\(([^()]*)\)',match[1]));contract=json.loads((work/'typed-contract.json').read_text())['modules'][0]
assert set(literals)=={p['name'] for p in contract['parameters']}
old=json.loads((base.parent/'json-tree/command.json').read_text());source=next(x for x in old if x.endswith('.sv'));cmd=[old[0],'--json-only','--flatten','--dump-tree','-DSYNTHESIS','-Wno-fatal','--top-module','CVA6CoreBlackbox','--Mdir',str(out),'--json-only-output',str(out/'CVA6CoreBlackbox.tree.json')]+['-G'+name+'='+literal for name,literal in literals.items()]+[source]
(out/'command.json').write_text(json.dumps(cmd,indent=2)+'\n')
if '--reuse' not in sys.argv:
 with (out/'verilator.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0
else:
 manifest=json.loads((work/'synthesis-normalized.xml.json').read_text())
 for p,h in manifest['sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
sys.path.insert(0,str(base.parent));from normalize_json import normalize
normalize(out,work/'synthesis-normalized.xml')
spec=importlib.util.spec_from_file_location('exact_dependencies',base/'dependencies.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);sys.setrecursionlimit(20000);a=mod.Analyzer(work/'synthesis-normalized.xml')
rows=[];differences=[];expected={p['port']:p for p in contract['outputs']}
for name,node in a.variables.items():
 if node.attrib.get('dir')!='output':continue
 deps,blockers=a.variable(a.canon(name),0,a.width(node));row=dict(port=name,width=a.width(node),inputs=sorted(deps),blockers=sorted(blockers));rows.append(row)
 if row['inputs']!=sorted({p for part in expected[name]['ranges'] for p in part['inputs']}) or blockers:differences.append(row)
bits=[]
for i in range(368):
 deps,blockers=a.variable(a.canon('trace_o'),i,1);row=dict(lo=i,width=1,inputs=sorted(deps),blockers=sorted(blockers))
 if bits and bits[-1]['inputs']==row['inputs'] and bits[-1]['blockers']==row['blockers']:bits[-1]['width']+=1
 else:bits.append(row)
if bits!=[dict(p,blockers=[]) for p in expected['trace_o']['ranges']]:differences.append(dict(trace_ranges=bits))
events={}
for block in a.scope:
 if block.tag!='always':continue
 tree=block.find('sentree')
 if tree is None:continue
 for item in tree:
  if item.attrib.get('edgeType') not in ['POS','NEG']:continue
  fields=list(item)
  identity=(item.attrib['edgeType'],tuple(sorted({port for v in fields if v.tag=='varref' for port in a.ports[a.canon(v.attrib['name'])]})))
  events[str(identity)]=events.get(str(identity),0)+1
assert events=={"('POS', ('clk_i',))":303,"('NEG', ('rst_ni',))":229},events
record=dict(passed=not differences and not a.unknown_lvalues,exact_circt_verilog_parameter_literals=literals,state_events=events,outputs=rows,trace_ranges=bits,differences=differences,unknown_lvalues=dict(a.unknown_lvalues),scope='Re-elaborate original preprocessed RTL with SYNTHESIS defined and the exact parameter literals emitted by CIRCT, including 32-bit unsized and 40-bit sized values. Corrected loop environment; all source outputs and each trace-bit range must match the candidate contract. All sequential process event identities are explicit.',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [native,Path(source),base/'dependencies.py',work/'synthesis-normalized.xml',work/'synthesis-normalized.xml.json',base.parent/'normalize_json.py',work/'typed-contract.json',out/'command.json',Path(__file__)]})
(work/'synthesis-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['passed'],len(differences),events,flush=True)

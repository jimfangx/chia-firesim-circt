from pathlib import Path
import json,re,hashlib,sys,itertools
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;sys.path.insert(0,str(out));from or_equivalence import prove,NODE,OR
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());record=load(base/'constellation-all104-target-fidelity-20261122/verification.json');assert len(record['targets'])==52;original=base/'constellation-remaining51-target-fidelity-20261122/TestConfig61';row=next(load(f) for f in (base/'constellation-target-baseline-20261122').glob('rows/*/result.json') if load(f)['target']=='constellation.test.TestConfig61' and load(f)['platform']=='f2');adapted=Path(row['input_dir']);loc=re.compile(r' @\[[^\]]*\]');module_re=re.compile(r'^  (?:module|extmodule)\s+(\w+)\s*:');inst_re=re.compile(r'^\s+inst (\S+) of (\S+)')
def collect(path):
 modules={};current=None
 for raw in path.read_text().splitlines(keepends=True):
  line=loc.sub('',raw);m=module_re.match(line)
  if m:current=m[1];assert current not in modules;modules[current]={'lines':[],'instances':[]}
  if current:
   modules[current]['lines'].append(line);m=inst_re.match(line)
   if m:modules[current]['instances'].append(m[2])
 return modules
def reach(modules):
 result=set();queue=['TestHarness']
 while queue:
  n=queue.pop();assert n in modules
  if n in result:continue
  result.add(n);queue.extend(modules[n]['instances'])
 return result
a,b=collect(original/'FireSim.fir'),collect(adapted/'FireSim.fir');ra,rb=reach(a),reach(b);assert ra==rb;changed=sorted(n for n in ra if a[n]!=b[n]);assert changed and all(re.fullmatch(r'InputUnit(?:_\d+)?',n) for n in changed);proofs=[]
# Universal four-state bitwise OR associativity and commutativity. A leaf is
# deliberately uninterpreted; its own predicate may be X or Z.
def four_or(a,b):
 if a=='1' or b=='1':return '1'
 if a==b=='0':return '0'
 return 'X'
for x,y,z in itertools.product('01XZ',repeat=3):assert four_or(four_or(x,y),z)==four_or(x,four_or(y,z))
for x,y in itertools.product('01XZ',repeat=2):assert four_or(x,y)==four_or(y,x)
annotations=load(original/'FireSim.anno.json')+load(adapted/'FireSim.anno.json')
for n in changed:
 before,after=''.join(a[n]['lines']),''.join(b[n]['lines']);p=prove(before,after)
 for internal in p['unobserved_OR_intermediates']:
  for annotation in annotations:
   target=annotation.get('target','')
   if ('|'+n+'>' in target or ':'+n+'>' in target):assert not re.search(r'(?<![A-Za-z0-9_$])'+re.escape(internal)+r'(?![A-Za-z0-9_$])',target),('observed annotation on changed intermediate',target)
 # Mutate an actual leaf edge to duplicate its neighbour. The proof must
 # reject the changed visible reduction rather than accept arbitrary OR text.
 faulted=None
 for line in after.splitlines(keepends=True):
  m=NODE.match(line)
  if not m or m[2] not in p['unobserved_OR_intermediates']:continue
  o=OR.fullmatch(m[3])
  if o and o[1]!=o[2] and o[1] in sum(p['equivalent_OR_boundary_roots'].values(),[]):
   faulted=after.replace(line,m[1]+'node '+m[2]+' = or('+o[2]+', '+o[2]+')\n',1);break
 assert faulted is not None
 try:prove(before,faulted)
 except AssertionError:rejected=True
 else:rejected=False
 assert rejected,('real missing-leaf mutation accepted',n)
 p.pop('normalized_module');p.update(module=n,original_sha256=hashlib.sha256(before.encode()).hexdigest(),adapted_sha256=hashlib.sha256(after.encode()).hexdigest(),missing_leaf_negative_rejected=True);proofs.append(p)
assert [x for x in load(original/'FireSim.anno.json') if 'widgetClass' in x]==[]
widgets=[x for x in load(adapted/'FireSim.anno.json') if 'widgetClass' in x];assert sorted(x['widgetClass'] for x in widgets)==sorted(['midas.widgets.ClockBridgeModule','midas.widgets.ResetPulseBridgeModule','midas.widgets.PeekPokeBridgeModule','firechip.goldengateimplementations.GroundTestBridgeModule']);lines={loc.sub('',l).strip() for l in (adapted/'FireSim.fir').read_text().splitlines()};assert {'inst dut of TestHarness','connect dut.clock, clockBridge.clocks[0]','connect dut.reset, resetBridge.reset','connect bridge.success, dut.io.success'}<=lines
j={'status':'passed_original_TestConfig61_OR_reassociation_equivalence','input_sha256':{str(p):D(p) for p in [Path(__file__),out/'or_equivalence.py',original/'FireSim.fir',original/'FireSim.anno.json',adapted/'FireSim.fir',adapted/'FireSim.anno.json']},'identical_reachable_instance_graph':True,'exact_identical_reachable_definitions':len(ra)-len(changed),'equivalent_OR_only_definitions':len(changed),'proofs':proofs,'universal_four_state_associativity_cases':64,'universal_four_state_commutativity_cases':16,'scope':'Original TestConfig61 harness against actual adapted baseline input. Every reachable module and instance edge retained. Only differences are pure one-bit OR reduction reassociation; source predicate leaves unchanged, root leaf multisets identical, altered intermediate nodes unobserved outside those reductions and untargeted by original annotations. Every other source statement remains byte-identical after source-location removal. Each actual module gets a missing-leaf fault control that must reject. This is a separate semantic proof, not an exact-byte fidelity claim, runtime check, current compiler replay or whole matrix completion.','full_matrix_complete':False};(out/'verification.json').write_text(json.dumps(j,indent=2)+'\n');print(j['status'],len(ra),len(changed),'OR-reassociated definitions',flush=True)

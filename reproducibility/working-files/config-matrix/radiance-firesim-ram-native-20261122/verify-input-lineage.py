from pathlib import Path
import re,json,hashlib,collections,copy
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text());old=next((base/'radiance-named-tensor-native-20261122').glob('inputs/*/result.json')).parent;new=next(out.glob('inputs/*/result.json')).parent
assert load(old/'result.json')['status']==load(new/'result.json')['status']=='elaborated';assert load(old/'result.json')['configs']==load(new/'result.json')['configs'];token=re.compile(r'(?P<string>"(?:\\.|[^"\\])*")|(?P<loc> @\[[^\]]*\])');mod=re.compile(r'^  (?:module|extmodule)\s+([^\s:]+)\s*:');raw_hashes={}
def modules(path):
 result={};current=None;h=None;length=0;rawhash=hashlib.sha256()
 with path.open(newline='') as f:
  for raw in f:
   rawhash.update(raw.encode());line=token.sub(lambda m:m[0] if m.lastgroup=='string' else '',raw);m=mod.match(line)
   if m:
    if current:result[current]={'sha256':h.hexdigest(),'bytes':length}
    current=m[1];assert current not in result;h=hashlib.sha256();length=0
   if current:body=line.encode();h.update(body);length+=len(body)
 if current:result[current]={'sha256':h.hexdigest(),'bytes':length}
 raw_hashes[str(path)]=rawhash.hexdigest();return result
x,y=modules(old/'FireSim.fir'),modules(new/'FireSim.fir');assert x==y,'Module hardware/string/clock/reset/port difference';assert len(x)==5562
for directory in [old,new]:assert load(directory/'result.json')['products']['FireSim.fir']==raw_hashes[str(directory/'FireSim.fir')]
a,b=load(old/'FireSim.anno.json'),load(new/'FireSim.anno.json');fixed=base/'radiance-firesim-ram-guard-20261122/VX_dp_ram.sv';original=base/'radiance-firesim-ram-guard-20261122/VX_dp_ram.original.sv';expected=copy.deepcopy(a);count=0
for r in expected:
 if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')=='VX_dp_ram.sv':assert r['text']==original.read_text();r['text']=fixed.read_text();count+=1
assert count==4;C=lambda values:collections.Counter(json.dumps(r,sort_keys=True) for r in values);assert C(expected)==C(b),'Unexpected annotation change'
def D(path):
 if str(path) in raw_hashes:return raw_hashes[str(path)]
 return hashlib.sha256(Path(path).read_bytes()).hexdigest()
inputs=[Path(__file__),old/'FireSim.fir',new/'FireSim.fir',old/'FireSim.anno.json',new/'FireSim.anno.json',old/'result.json',new/'result.json',fixed,original,base/'radiance-firesim-ram-frontend-20261122/frontend-build.json',base/'radiance-firesim-ram-guard-20261122/RAM-verification-v3.json'];j={'status':'passed_resource_only_missing_FireSim_RAM_guard_input_lineage','input_sha256':{str(p):D(p) for p in inputs},'exact_identical_full_module_definitions':len(x),'annotation_objects_compared':len(a),'expected_resource_annotation_copies':count,'module_hashes':x,'scope':'All5562full module/extmodule bodies and every string/operation/port/clock/reset/state/instance retained exactly after source metadata locations only. Original tensor-named frontend has existing full original architecture proof; this child changes only four copies of one SV resource by the two guarded FIRESIM directives. All12497annotation objects match as exact multisets after precisely that text substitution. FIRRTL read hashes match actual generator receipts. Original-vs-FireSim16variant320000word RAM behavior has separate proof. No native/SDK/RTL consumer/FPGA matrix pass inferred.','full_matrix_complete':False};(out/'input-lineage-verification.json').write_text(json.dumps(j,indent=2)+'\n');print(j['status'],len(x),len(a),flush=True)

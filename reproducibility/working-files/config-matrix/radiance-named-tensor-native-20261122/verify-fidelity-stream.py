from pathlib import Path
import json,hashlib,re
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text())
def D(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
oldrow=load(next((base/'radiance-1cd6-native-20261122').glob('rows/*/result.json')));old=Path(oldrow['input_dir']);newdirs=[p.parent for p in out.glob('inputs/*/result.json') if load(p).get('status')=='elaborated'];assert len(newdirs)==1;new=newdirs[0];assert load(old/'result.json')['configs']==load(new/'result.json')['configs'];pattern=re.compile(r'^  (?:module|extmodule)\s+([^\s:]+)\s*:');mapping={}
with (new/'FireSim.fir').open() as f:
 for line in f:
  m=pattern.match(line)
  if m and m[1].startswith('TensorDotProductUnitFP32_2'):
   n=m[1];assert n=='TensorDotProductUnitFP32_2' or re.fullmatch(r'TensorDotProductUnitFP32_2_\d+',n);mapping[n]=n.replace('TensorDotProductUnitFP32_2','TensorDotProductUnit',1)
assert mapping and len(set(mapping.values()))==len(mapping);names='|'.join(re.escape(n) for n in sorted(mapping,key=lambda n:-len(n)));token=re.compile(r'(?P<string>"(?:\\.|[^"\\])*")|(?P<location> @\[[^\]]*\])|(?P<name>(?<![A-Za-z0-9_$])(?:'+names+r')(?![A-Za-z0-9_$]))')
def normalize(line):
 def replace(m):
  if m.lastgroup=='string':return m[0]
  if m.lastgroup=='location':return ''
  return mapping[m[0]]
 return token.sub(replace,line)
def modules(path):
 result={};current=None;hasher=None;size=0
 with path.open() as f:
  for raw in f:
   line=normalize(raw);m=pattern.match(line)
   if m:
    if current:result[current]={'sha256':hasher.hexdigest(),'bytes':size}
    current=m[1];assert current not in result;hasher=hashlib.sha256();size=0
   if current:
    body=line.encode();hasher.update(body);size+=len(body)
 if current:result[current]={'sha256':hasher.hexdigest(),'bytes':size}
 return result
x,y=modules(old/'FireSim.fir'),modules(new/'FireSim.fir');changed=sorted(n for n in set(x)&set(y) if x[n]!=y[n]);missing=sorted(set(x)-set(y));added=sorted(set(y)-set(x));(out/'fidelity-stream-differences.json').write_text(json.dumps({'changed_modules':changed,'missing_modules':missing,'added_modules':added,'old_definition_count':len(x),'new_definition_count':len(y),'private_name_map':mapping},indent=2)+'\n');assert not changed and not missing and not added,(changed,missing,added)
print('Complete streamed FIRRTL alpha-equivalence passed',len(x),'definitions',flush=True)
a,b=load(old/'FireSim.anno.json'),load(new/'FireSim.anno.json');ab=[r for r in a if 'widgetClass' in r];bb=[r for r in b if 'widgetClass' in r];assert ab==bb;name='VX_tensor_dpu.sv';original=[r for r in a if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')==name];actual=[r for r in b if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')==name];assert len(original)==len(actual)==1;text=original[0]['text'];assert text.count('TensorDotProductUnit fedp (')==2;expected=text.replace('TensorDotProductUnit fedp (','TensorDotProductUnitFP16_4 fedp (',1).replace('TensorDotProductUnit fedp (','TensorDotProductUnitFP32_2 fedp (',1);assert actual[0]['text']==expected
others=lambda rows:sorted((r.get('target'),r['name'],r['text']) for r in rows if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')!=name);assert others(a)==others(b)
inputs=[Path(__file__),old/'FireSim.fir',new/'FireSim.fir',old/'FireSim.anno.json',new/'FireSim.anno.json',old/'result.json',new/'result.json',base/'radiance-tensor-abi-frontend-20261122/frontend-build.json'];j={'status':'passed_streamed_all_original_Radiance_definitions_alpha_equivalent','input_sha256':{str(p):D(p) for p in inputs},'identical_normalized_definitions':len(x),'private_helper_renames':mapping,'original_bridge_constructors_unchanged':len(ab),'all_other_inline_resource_payloads_unchanged':len(others(a)),'changed_resource':'VX_tensor_dpu.sv','resource_changed_only_two_expected_private_module_call_identifiers':True,'module_hashes':x,'scope':'Stream every complete module/extmodule body in both463MiB original/current frontend FIRRTL inputs. Remove source locations and rename only explicit unquoted private DPU module identifiers; preserve string literals, all operations, constants, types, clocks/resets, ports and instance connections. Exact entire module SHA256/byte-size equality after that bijection; no generic expression normalization or dropped statements. Same configuration composition, all bridge constructors and every other inline resource unchanged. Two expected private call names are the only resource text changes. Actual native/SDK/full RTL consumer and full matrix remain separate.','full_matrix_complete':False};(out/'fidelity-verification-stream.json').write_text(json.dumps(j,indent=2)+'\n');print(j['status'],len(x),flush=True)

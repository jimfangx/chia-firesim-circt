from pathlib import Path
import json,hashlib,re,collections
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
front=base/'radiance-tensor-abi-frontend-20261122';original_scala=front/'original/TensorDPU.scala';fixed_scala=front/'source/TensorDPU.scala';oldlines=original_scala.read_text().splitlines();newlines=fixed_scala.read_text().splitlines();oldnums=[i+1 for i,l in enumerate(oldlines) if 'assert(inputs.valid === inC.valid,' in l];newnums=[i+1 for i,l in enumerate(newlines) if 'assert(inputs.valid === inC.valid,' in l];assert oldnums==[204] and newnums==[208];assert oldlines[203]==newlines[207];old_location='TensorDPU.scala:204 assert(inputs.valid === inC.valid,';new_location='TensorDPU.scala:208 assert(inputs.valid === inC.valid,';diagnostic_modules={'DotProductPipe','DotProductPipe_1','DotProductPipe_2','DotProductPipe_3'};diagnostics={'old':0,'new':0}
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
    if current in diagnostic_modules:
     expected_location=new_location if path==new/'FireSim.fir' else old_location
     if expected_location in line:
      assert 'printf(clock, UInt<1>(0h1), ' in line and 'Assertion failed: adder inputs valid and C pipe valid went out-of-sync' in line and line.count(expected_location)==1
      diagnostics['new' if path==new/'FireSim.fir' else 'old']+=1
      if path==new/'FireSim.fir':line=line.replace(new_location,old_location)
    body=line.encode();hasher.update(body);size+=len(body)
 if current:result[current]={'sha256':hasher.hexdigest(),'bytes':size}
 return result
x,y=modules(old/'FireSim.fir'),modules(new/'FireSim.fir');changed=sorted(n for n in set(x)&set(y) if x[n]!=y[n]);missing=sorted(set(x)-set(y));added=sorted(set(y)-set(x));(out/'fidelity-stream-complete-differences.json').write_text(json.dumps({'changed_modules':changed,'missing_modules':missing,'added_modules':added,'old_definition_count':len(x),'new_definition_count':len(y),'private_name_map':mapping},indent=2)+'\n');assert not changed and not missing and not added,(changed,missing,added);assert diagnostics=={'old':4,'new':4}
(out/'hardware-definition-verification.json').write_text(json.dumps({'status':'passed_all5562_streamed_Radiance_hardware_definitions_with_explicit_diagnostic_shift','input_sha256':{str(p):D(p) for p in [Path(__file__),old/'FireSim.fir',new/'FireSim.fir',original_scala,fixed_scala]},'module_hashes':x,'private_helper_renames':mapping,'diagnostic_message_source_line_change':{'from':204,'to':208,'matched':diagnostics},'scope':'Every complete hardware module body compared after only explicit private ABI name mapping, source-location metadata removal and four exact unchanged assertion message source-line pointers. Resource/bridge audit is separate below.','full_matrix_complete':False},indent=2)+'\n')
print('Complete streamed FIRRTL hardware and assertion condition equivalence passed',len(x),'definitions',flush=True)
a,b=load(old/'FireSim.anno.json'),load(new/'FireSim.anno.json');ab=[r for r in a if 'widgetClass' in r];bb=[r for r in b if 'widgetClass' in r];assert ab==bb;name='VX_tensor_dpu.sv';original=[r for r in a if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')==name];actual=[r for r in b if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')==name];assert original and len(original)==len(actual);expected_annotations=[]
for item in original:
 text=item['text'];assert text.count('TensorDotProductUnit fedp (')==2;expected=text.replace('TensorDotProductUnit fedp (','TensorDotProductUnitFP16_4 fedp (',1).replace('TensorDotProductUnit fedp (','TensorDotProductUnitFP32_2 fedp (',1);updated=dict(item);updated['text']=expected;expected_annotations.append(updated)
assert collections.Counter(json.dumps(item,sort_keys=True) for item in expected_annotations)==collections.Counter(json.dumps(item,sort_keys=True) for item in actual)
others=lambda rows:sorted((r.get('target'),r['name'],r['text']) for r in rows if r.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and r.get('name')!=name);assert others(a)==others(b)
inputs=[Path(__file__),old/'FireSim.fir',new/'FireSim.fir',old/'FireSim.anno.json',new/'FireSim.anno.json',old/'result.json',new/'result.json',base/'radiance-tensor-abi-frontend-20261122/frontend-build.json',original_scala,fixed_scala];j={'status':'passed_all_original_Radiance_hardware_checks_with_ABI_names_and_explicit_diagnostic_line_shift','input_sha256':{str(p):D(p) for p in inputs},'identical_normalized_definitions':len(x),'private_helper_renames':mapping,'original_bridge_constructors_unchanged':len(ab),'all_other_inline_resource_payloads_unchanged':len(others(a)),'changed_resource':'VX_tensor_dpu.sv','resource_changed_only_two_expected_private_module_call_identifiers':True,'assert_diagnostic_location_change':{'file':'TensorDPU.scala','before':204,'after':208,'original_messages':diagnostics['old'],'new_messages':diagnostics['new'],'assertion_source_statement_identical':True,'reason':'Four added source naming/comment lines move the unchanged original assertion by four lines.'},'module_hashes':x,'scope':'Stream every complete module/extmodule body in both463MiB original/current frontend FIRRTL inputs. Remove source locations and rename only explicit unquoted private DPU module identifiers; preserve all operations, constants, types, clocks/resets, ports and instance connections; preserve string literals except exactly four unchanged assertion messages whose source pointer moves from TensorDPU.scala:204 to208, as verified against both Scala snapshots. Exact entire module SHA256/byte-size equality after that bijection; no generic expression normalization or dropped statements. Same configuration composition, all bridge constructors and every other inline resource unchanged. Two expected private call names are the only resource text changes. Actual native/SDK/full RTL consumer and full matrix remain separate.','full_matrix_complete':False};(out/'fidelity-verification-complete.json').write_text(json.dumps(j,indent=2)+'\n');print(j['status'],len(x),flush=True)

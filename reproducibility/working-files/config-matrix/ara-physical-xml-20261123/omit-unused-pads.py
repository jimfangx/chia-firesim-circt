from pathlib import Path
import re,json,hashlib
out=Path(__file__).resolve().parent;source=Path('/scratch/jfx/fsim-circt/.local/config-matrix/ara-physical-source-profile-20261123/AraBlackbox.closed-physical-original-assert-flags-v2.sv');text=source.read_text();D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();names={'pad_functional_pd','pad_functional_pu'}
def spans(text):
 masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:' '*len(m[0]),text,flags=re.S);blocks={};opened=None
 for m in re.finditer(r'\b(?:module\s+(?:(?:automatic|static)\s+)?([A-Za-z_$][\w$]*)|endmodule)\b',masked):
  if m[1]:assert opened is None;opened=(m[1],m.start())
  else:
   assert opened is not None;name,start=opened;assert name not in blocks;blocks[name]=(start,m.end());opened=None
 assert opened is None and names<=blocks.keys();outside=list(masked)
 for n in names:
  a,b=blocks[n];outside[a:b]=' '*(b-a)
 outside=''.join(outside)
 for n in names:
  if re.search(r'\b'+re.escape(n)+r'\b',outside):raise ValueError('Cannot omit referenced pad definition: '+n)
 return blocks
blocks=spans(text);failed=False
try:spans(text+'\npad_functional_pd connected_pad();\n')
except ValueError:failed=True
assert failed
body=list(text)
for n in names:
 a,b=blocks[n];body[a:b]=['\n' if x=='\n' else ' ' for x in text[a:b]]
body=''.join(body);target=out/'AraBlackbox.analysis-physical.sv';assert not target.exists();target.write_text(body);assert len(body)==len(text)
for n,(a,b) in blocks.items():
 if n not in names:assert body[a:b]==text[a:b]
j={'status':'passed_unreferenced_legacy_pad_omission_for_analysis_only','input_sha256':{str(p):D(p) for p in [Path(__file__),source,Path('/scratch/jfx/fsim-circt/.local/config-matrix/ara-physical-source-profile-20261123/verification.json')]},'original_module_definitions':len(blocks),'omitted_definitions':{n:{'byte_start':blocks[n][0],'byte_end':blocks[n][1],'sha256':hashlib.sha256(text[slice(*blocks[n])].encode()).hexdigest()} for n in sorted(names)},'output_sha256':D(target),'other_module_bodies_byte_identical':len(blocks)-len(names),'external_module_name_references':0,'negative_connected_pad_control_rejected':True,'scope':'Analysis-only input omits exactly two legacy library pad definitions using unsupported rpmos primitives, after proving neither identifier occurs anywhere outside those definitions in the complete preprocessed source. Every other module body is byte-identical. Raw source trees, original filelists and both full resource bundles remain untouched. Physical SYNTHESIS source and original assertion diagnostic flag. No unsupported-language blackboxing flag, source statement deletion from any retained module, hardware substitution, native pass or contract claim.','full_matrix_complete':False};(out/'pad-analysis-verification.json').write_text(json.dumps(j,indent=2)+'\n');print(j['status'],len(blocks)-2,'other module bodies unchanged',flush=True)

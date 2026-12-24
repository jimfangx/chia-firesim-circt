from pathlib import Path
import json,re,hashlib,difflib
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;old=base/'cloned-v4-index-native-20261122/native-f2';new=base/'fame-completion-batch-20261123/large64/f2/candidate'
def D(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def modules(p):
 text=p.read_text();starts=list(re.finditer(r'^module\s+([A-Za-z0-9_$]+)\b',text,re.M));result={}
 for m in starts:
  end=text.index('endmodule',m.end())+len('endmodule');name=m.group(1);assert name not in result,name;result[name]=text[m.start():end]
 return result
previous=modules(old/'FireSim-generated.sv');current=modules(new/'FireSim-generated.sv');changed=[];examples=[]
for name in sorted(set(previous)&set(current)):
 if previous[name]==current[name]:continue
 before=previous[name].splitlines(True);after=current[name].splitlines(True);changed.append(dict(name=name,old_lines=len(before),new_lines=len(after)))
 if len(examples)<12:
  differences=[]
  for line in difflib.unified_diff(before,after,n=2):
   differences.append(line)
   if len(differences)>=90:break
  examples.append(dict(name=name,first_diff=''.join(differences)))
a=json.loads((old/'FireSim-generated.memory-origins.json').read_text());b=json.loads((new/'FireSim-generated.memory-origins.json').read_text());a.pop('binding');b.pop('binding')
record=dict(status='module_differences_recorded_requires_semantic_qualification',old_module_count=len(previous),new_module_count=len(current),removed_modules=sorted(set(previous)-set(current)),added_modules=sorted(set(current)-set(previous)),changed_modules=changed,first_examples=examples,memory_origins_equal_except_exact_RTL_prefix_binding=a==b,input_sha256={str(p):D(p) for p in [Path(__file__),old/'FireSim-generated.sv',new/'FireSim-generated.sv',old/'FireSim-generated.memory-origins.json',new/'FireSim-generated.memory-origins.json']},scope='Read-only diagnosis of actual terminal3c7large64F2 native0/resource0 harness product-byte rejection; no SDK/fullRTL/platform/semantic-equivalence pass inferred.',full_matrix_complete=False)
(out/'module-differences.json').write_text(json.dumps(record,indent=2)+'\n');print('modules',len(previous),len(current),'changed',len(changed),'removed',record['removed_modules'],'added',record['added_modules'],'memory metadata except binding equal',a==b,flush=True)
print('\n'.join(x['name'] for x in changed[:25]),flush=True)

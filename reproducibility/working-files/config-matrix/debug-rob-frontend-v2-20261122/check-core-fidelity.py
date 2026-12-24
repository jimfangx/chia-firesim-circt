from pathlib import Path
import re,json,hashlib,sys,difflib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));from hardware_fidelity import collect,reachable,LOCATION
old=root/'.local/config-matrix/current-frontend-debugrob-eligibility-20261120/inputs/d0f87a372571329d90cd5bdc4186049ba9cc643c583132f14552e5306057f8cf/FireSim.fir'
new=next((out/'native-first/inputs').glob('*/FireSim.fir'))
def bodies(p):
 text=LOCATION.sub('',p.read_text());marks=list(re.finditer(r'^  (?:ext)?module (\w+)\b',text,re.M));return {m[1]:text[m.start():marks[i+1].start() if i+1<len(marks) else len(text)] for i,m in enumerate(marks)}
a,b=bodies(old),bodies(new);ga,gb=collect(old),collect(new);ra,rb=reachable(ga,'DigitalTop'),reachable(gb,'DigitalTop')
oldadapters={n for n in ra if re.fullmatch(r'DebugROB(?:PushTrace|PushWb|PopTrace)(?:_\d+)?',n)}
newadapters={n for n in rb if re.fullmatch(r'SourceDebugROB(?:PushTrace|PushWb|PopTrace)(?:_\d+)?',n)}
assert ra-oldadapters==rb-newadapters
changes=[];same=0
for name in sorted(ra-oldadapters):
 original=a[name];adapted=b[name]
 if original==adapted:same+=1;continue
 oldinst=re.findall(r'^    inst (\w+) of (DebugROB(?:PushTrace|PushWb|PopTrace)(?:_\d+)?)\b',original,re.M)
 newinst=re.findall(r'^    inst (\w+) of (SourceDebugROB(?:PushTrace|PushWb|PopTrace)(?:_\d+)?)\b',adapted,re.M)
 assert len(oldinst)==len(newinst)>0,name
 mapping={};temp={}
 for (oi,om),(ni,nm) in zip(oldinst,newinst):
  assert nm=='Source'+om,(name,om,nm);mapping[ni]=oi
  adapted=re.sub(r'(^    inst )'+re.escape(ni)+r'( of )'+re.escape(nm)+r'\b',lambda m:m[1]+oi+m[2]+om,adapted,flags=re.M)
  adapted=re.sub(r'\b'+re.escape(ni)+r'\.io\b',oi,adapted)
  # Pop result Wire is the same original TracedInstruction type and same
  # connection, but its helper-local Scala variable is named result vs trace.
  if 'PopTrace' in om:
   oldfields=re.findall(r'^    connect (\w+)\.(\w+), '+re.escape(oi)+r'\.trace\.(\w+)\s*$',original,re.M)
   y=re.search(r'^    connect (\w+), '+re.escape(oi)+r'\.trace\s*$',adapted,re.M)
   assert y and len(oldfields)==9 and len({d for d,f,g in oldfields})==1,(oi,name)
   assert all(f==g for d,f,g in oldfields) and {f for d,f,g in oldfields}=={'valid','iaddr','insn','priv','exception','interrupt','cause','tval','wdata'}
   temp[y[1]]=oldfields[0][0]
   expanded='\n'.join('    connect '+y[1]+'.'+f+', '+oi+'.trace.'+f for d,f,g in oldfields)
   adapted=adapted[:y.start()]+expanded+adapted[y.end():]
 for n,o in temp.items():adapted=re.sub(r'\b'+re.escape(n)+r'\b',o,adapted)
 if original!=adapted:
  (out/(name+'-fidelity.diff')).write_text(''.join(difflib.unified_diff(original.splitlines(True),adapted.splitlines(True))))
  raise AssertionError('Core operations differ beyond audited adapter references: '+name)
 changes.append({'module':name,'adapter_instance_names':mapping,'pop_result_wire_names':temp,'all_other_lines_identical_after_9field_pop_bulk_expansion':True})
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
record={'status':'passed','input_sha256':{str(p):D(p) for p in [Path(__file__),old,new]},'identical_nonadapter_definitions':same,'reference_renamed_definitions':changes,'original_DPI_definitions':sorted(oldadapters),'new_source_shim_definitions':sorted(newadapters),'scope':'Complete reachable DigitalTop source hardware excluding explicitly replaced DebugROB modules. Only adapter instance/module names, original blackbox io flattening and helper pop-result wire names are normalized; all other module/port/type/constant/clock/reset/statement lines identical. This does not establish shim or host runtime equivalence; separate source and native protocol proofs required.','full_matrix_complete':False}
(out/'core-fidelity.json').write_text(json.dumps(record,indent=2)+'\n');print('Original core/source fidelity',same,'unchanged defs;',len(changes),'adapter-reference-only defs')

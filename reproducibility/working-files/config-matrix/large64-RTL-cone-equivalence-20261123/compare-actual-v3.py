from pathlib import Path
import json,hashlib,re,importlib.util,traceback,shutil,sys
sys.setrecursionlimit(20000)
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('cones',out/'cones.py');cones=importlib.util.module_from_spec(spec);spec.loader.exec_module(cones)
controls=json.loads((out/'controls-verification-v4.json').read_text());assert controls['status'].startswith('passed_') and controls['analyzer_sha256']==D(out/'cones.py') and controls['negative_cases']==20
provenance=json.loads((out/'full-xml-verification.json').read_text());assert provenance['status']=='passed_both_complete_original64core_RTL_XML_elaborations_not_equivalence'
for c in provenance['cases']:
 assert c['returncode']==0 and D(out/(c['name']+'-full.xml'))==c['xml_sha256']
 for p,h in c['input_sha256'].items():assert D(p)==h
input_sha={str(p):D(p) for p in [Path(__file__),out/'cones.py',out/'controls-verification-v4.json',out/'full-xml-verification.json']}
version=out/'analyzer-versions'/D(out/'cones.py');version.mkdir(parents=True,exist_ok=True)
for name in ['cones.py','test-cones-v4.py','controls-verification-v4.json']:
 target=version/name
 if target.exists():assert D(target)==D(out/name)
 else:shutil.copy2(out/name,target)

def split(path):
 text=path.read_text();matches=list(re.finditer(r'^module\s+([A-Za-z0-9_$]+)\b',text,re.M));modules={};gaps=[];last=0
 for m in matches:
  end=text.index('endmodule',m.end())+len('endmodule');modules[m.group(1)]=text[m.start():end];gaps.append(text[last:m.start()]);last=end
 gaps.append(text[last:]);return modules,gaps
oldsrc=base/'cloned-v4-index-native-20261122/native-f2/FireSim-generated.sv';newsrc=base/'fame-completion-batch-20261123/large64/f2/candidate/FireSim-generated.sv'
oldsv,oldgaps=split(oldsrc);newsv,newgaps=split(newsrc)
assert not set(oldsv)-set(newsv)
changed={n for n in oldsv if oldsv[n]!=newsv[n]};assert len(changed)==87
assert list(oldsv)==[n for n in newsv if n in oldsv]
# Context-sensitive macros are not eligible for body-identity reasoning.
assert not any(x in oldsrc.read_text()+newsrc.read_text() for x in ['__FILE__','__LINE__','__COUNTER__'])
TOKEN=re.compile(r'"(?:[^"\\]|\\.)*"|//[^\n]*|/\*[\s\S]*?\*/|\\[^\s]+|[A-Za-z_$][A-Za-z0-9_$]*|[^\s]')
def tokens(s,own=None):return tuple('@SELF' if x==own else x for x in TOKEN.findall(s) if not x.startswith(('//','/*')))
assert tokens(''.join(oldgaps))==tokens(''.join(newgaps))
assert not any(re.search(r'`(?:define|undef|include|line)\b',oldsv[n]+newsv[n]) for n in changed)
for n in set(newsv)-set(oldsv):assert not re.search(r'`(?:define|undef|include|line)\b',newsv[n])
old_skeletons={};new_skeletons={};om,op,ot,oc=cones.load_xml(out/'old-full.xml',changed,old_skeletons);nm,np,nt,nc=cones.load_xml(out/'new-full.xml',changed,new_skeletons)
old_constants=cones.Constants(old_skeletons,ot);new_constants=cones.Constants(new_skeletons,nt)
record=dict(status='running_local_old_observable_transition_contracts',analyzer_sha256=D(out/'cones.py'),input_sha256=input_sha,old_modules=len(oldsv),new_modules=len(newsv),unchanged_exact_SV_modules=len(oldsv)-len(changed),changed_modules=sorted(changed),added_modules=sorted(set(newsv)-set(oldsv)),global_preprocessor_context_identical=True,results=[],unresolved_module_edges=[],scope='All exact complete original64core F2 olda9/new3c7 publishedRTL; same SYNTHESIS Verilator profile. Hierarchical cut-point comparison of every old output and old child input, with old transitive functional state events/next-state/initial conditions. Extra retained debug logic is present and unconstrained; all changed modules must qualify, all unchanged bodies/context must match, and all changed child-module edges must close. No four-state/runtime/FPGA/fullmatrix claim.',full_matrix_complete=False)
p=out/'actual-v3.json';assert not p.exists()
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
for name in sorted(changed):
 try:
  if name not in om or name not in nm:raise cones.Unsupported('changed module omitted by selected top elaboration')
  pool=cones.Pool();a=cones.Contract(om[name],op,ot,pool,name,old_constants);b=cones.Contract(nm[name],np,nt,pool,name,new_constants);r=cones.compare(a,b,pool);r['module']=name;r['DAG_nodes']=len(pool.nodes)
  for cell,(ad,ac) in a.cells.items():
   if cell not in b.cells:record['unresolved_module_edges'].append(dict(module=name,cell=cell,error='old child removed'));continue
   bd,bc=b.cells[cell];ao=oc[ad];bo=nc[bd]
   if ao==bo:continue
   if ao not in oldsv or bo not in newsv or tokens(oldsv[ao],ao)!=tokens(newsv[bo],bo):record['unresolved_module_edges'].append(dict(module=name,cell=cell,old=ao,new=bo,error='child type changed without identical complete body'))
 except Exception as error:
  r=dict(module=name,passed_local_transition_contract=False,unsupported=repr(error),traceback=traceback.format_exc())
 record['results'].append(r);save();print(name,r.get('passed_local_transition_contract'),r.get('unsupported'),len(r.get('errors',[])),flush=True)
assert all(D(p)==h for p,h in input_sha.items())
passed=all(r['passed_local_transition_contract'] for r in record['results']) and not record['unresolved_module_edges']
record.update(status='passed_all87_hierarchical_old_observable_transition_contracts' if passed else 'unqualified_some_old_observable_transition_contracts_or_edges',passed=passed,passed_modules=sum(r['passed_local_transition_contract'] for r in record['results']),constant_bindings={'old':len(old_constants.used),'new':len(new_constants.used)});save();print(record['status'],record['passed_modules'],flush=True)

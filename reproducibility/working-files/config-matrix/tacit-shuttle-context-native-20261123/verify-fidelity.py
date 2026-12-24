from pathlib import Path
import collections,hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def remove_locations(line):
 # Source-info syntax outside literals only. A printf message containing
 # "@[text]" must remain part of the hardware definition being compared.
 result=[];i=0;quoted=False
 while i<len(line):
  c=line[i]
  if quoted and c=='\\':result.append(line[i:i+2]);i+=2;continue
  if c=='"':quoted=not quoted;result.append(c);i+=1;continue
  if not quoted and line.startswith(' @[',i):
   depth=1;j=i+3
   while j<len(line) and depth:
    depth+=(line[j]=='[')-(line[j]==']');j+=1
   assert depth==0,'malformed source location';i=j;continue
  result.append(c);i+=1
 assert not quoted,'multiline FIRRTL literal is not admitted';return ''.join(result)
assert remove_locations('printf(clock,en,"literal @[keep]",x) @[File.scala 1:2]\n')=='printf(clock,en,"literal @[keep]",x)\n'

def modules(path, admit_context=False):
 records={};name=None;raw=normal=None;connections=[];groups=[]
 def finish():
  if name is not None:records[name]=dict(raw_sha256=raw.hexdigest(),hardware_sha256=normal.hexdigest())
 with Path(path).open() as stream:
  for line in stream:
   match=re.match(r'^  (?:module|extmodule)\s+(\S+)\s*:',line)
   if match:
    finish();name=match[1];assert name not in records;raw=hashlib.sha256();normal=hashlib.sha256()
   if name is None:continue
   raw.update(line.encode());clean=remove_locations(line)
   if name=='ShuttleCore':
    group=re.fullmatch(r'    connect io\.trace_core_ingress\.group\[(\d+)\], trace_ingress(?:_\d+)?\.io\.out\n',clean)
    if group:groups.append(int(group[1]))
    if clean=='    connect io.trace_core_ingress.ctx, csr.io.ptbr.asid\n':
     assert admit_context,'Unexpected context assignment';connections.append(clean);continue
   normal.update(clean.encode())
 finish();return records,connections,groups
proof=load(out/'elaboration-verification.json');assert proof['status']=='passed_both_original_and_context_fixed_three_target_elaborations';pins={str(p):D(p) for p in [Path(__file__),out/'elaboration-verification.json']};cases={(c['variant'],c['target']):c for c in proof['cases']};targets=['chipyard.TacitRocketConfig','chipyard.TacitShuttleConfig','chipyard.ShuttleConfig'];record=dict(status='running',input_sha256=pins,cases=[],scope='Compare every generated module/extmodule definition and all annotation objects before and after the isolated source repair. Exact original body preserved modulo source-location metadata and only direct CSR-ASID trace-context connects in TacitShuttle Core. Ordinary Shuttle and TacitRocket must be fully hardware identical. Only target-directory annotation relocation is admitted. No native/SDK/RTL/runtime/platform pass inferred.',full_matrix_complete=False)
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'fidelity-verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for target in targets:
 a,b=[Path(cases[(v,target)]['receipt']) for v in ['parent','fixed']];before,after=load(a),load(b);assert before['status']==after['status']=='elaborated' and before['configs']==after['configs'];pins[str(a)]=D(a);pins[str(b)]=D(b)
 for p,j in [(a,before),(b,after)]:
  for name,sha in j['products'].items():assert D(p.parent/name)==sha;pins[str(p.parent/name)]=sha
 am,old,ag=modules(a.parent/'FireSim.fir');bm,new,bg=modules(b.parent/'FireSim.fir',target=='chipyard.TacitShuttleConfig');assert not old and set(am)==set(bm);assert all(am[n]['hardware_sha256']==bm[n]['hardware_sha256'] for n in am),[n for n in am if am[n]['hardware_sha256']!=bm[n]['hardware_sha256']]
 if target=='chipyard.TacitShuttleConfig':assert ag==bg==[0,1] and len(new)==2
 else:assert not new
 aa,bb=[load(p.parent/'FireSim.anno.json') for p in [a,b]];relocations=0
 for row in aa:
  if row.get('class')=='firrtl.options.TargetDirAnnotation' and row.get('directory')==str(a.parent):row['directory']=str(b.parent);relocations+=1
 canonical=lambda rows:collections.Counter(json.dumps(r,sort_keys=True,separators=(',',':')) for r in rows);assert canonical(aa)==canonical(bb),(target,'unexpected annotation changes')
 entry=dict(target=target,original_module_definitions=len(am),identical_existing_hardware_definitions=len(am),added_direct_ASID_context_connections=len(new),existing_trace_ingress_group_indices=ag,annotation_objects=len(aa),target_directory_metadata_relocations=relocations,module_sha256={n:v['hardware_sha256'] for n,v in am.items()});record['cases'].append(entry);save();print(target,len(am),'original definitions preserved;',len(new),'direct ASID connects added',flush=True)
record['status']='passed_all_three_original_targets_with_only_two_TacitShuttle_ASID_context_connects';save()

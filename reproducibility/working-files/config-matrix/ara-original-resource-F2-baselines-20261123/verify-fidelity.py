from pathlib import Path
import json,hashlib,re,collections
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as stream:
  for block in iter(lambda:stream.read(4*1024*1024),b''):h.update(block)
 return h.hexdigest()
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
def modules(path):
 records={};name=None;raw=normalized=None
 def finish():
  if name is not None:records[name]=dict(raw_sha256=raw.hexdigest(),hardware_sha256=normalized.hexdigest())
 with Path(path).open() as stream:
  for line in stream:
   match=re.match(r'^  (?:module|extmodule)\s+(\S+)\s*:',line)
   if match:
    finish();name=match[1];assert name not in records;raw=hashlib.sha256();normalized=hashlib.sha256()
   if name is not None:raw.update(line.encode());normalized.update(remove_locations(line).encode())
 finish();return records
frontend=load(base/'ara-comments-preserved-20261123/frontend-build.json');assert frontend['status']=='built_isolated_complete_original_Ara_resource_frontend' and D(frontend['frontend'])==frontend['frontend_sha256'];bundle=Path(load(base/'ara-comments-preserved-20261123/bundle-verification.json')['bundle']);replacement=bundle.read_text();original=(root/'generators/ara/src/main/resources/ara/vsrc/AraBlackbox.sv').read_text();reference={}
for f in (base/'current-source-remaining-baseline-20261120').glob('inputs/*/result.json'):
 j=load(f)
 if j.get('target') in ['chipyard.V4096Ara2LaneRocketConfig','chipyard.V4096Ara2LaneShuttleConfig','chipyard.V8192Ara4LaneRocketConfig','chipyard.V8192Ara4LaneShuttleConfig']:reference[j['target']]=f
elab=load(out/'elaboration-verification.json');assert elab['status']=='passed_all_four_original_Ara_closed_resource_FireSim_elaborations';pins={str(p):D(p) for p in [Path(__file__),bundle,base/'ara-comments-preserved-20261123/frontend-build.json',out/'elaboration-verification.json']};record=dict(status='running',input_sha256=pins,cases=[],scope='All original frontend module/extmodule definitions and all annotation objects for each original Ara config. Ignore only source metadata outside quoted literals. Admit only replacement of exact original wrapper resource by exact complete original dual-profile source bundle and explicit output-directory metadata relocation; all other hardware, constants, widths, assertions, clocks/resets, instances, bridge constructors and annotations must remain identical. Resource closure hardware has separate source-profile/clock/data proofs. No native/SDK/RTL/runtime/platform pass inferred.',full_matrix_complete=False)
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'fidelity-verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for case in elab['cases']:
 before=reference[case['target']];after=Path(case['receipt']);a=load(before);b=load(after);assert a['status']==b['status']=='elaborated' and a['configs']==b['configs'];pins[str(before)]=D(before);pins[str(after)]=D(after)
 for f,j in [(before,a),(after,b)]:
  for n,h in j['products'].items():assert D(f.parent/n)==h
 left,right=before.parent/'FireSim.fir',after.parent/'FireSim.fir';pins[str(left)]=D(left);pins[str(right)]=D(right);am,bm=modules(left),modules(right);assert set(am)==set(bm),(case['target'],'module names changed');changed=[n for n in am if am[n]['hardware_sha256']!=bm[n]['hardware_sha256']];assert not changed,(case['target'],'hardware changed',changed);raw_identical=sum(am[n]['raw_sha256']==bm[n]['raw_sha256'] for n in am)
 aa,bb=load(before.parent/'FireSim.anno.json'),load(after.parent/'FireSim.anno.json');pins[str(before.parent/'FireSim.anno.json')]=D(before.parent/'FireSim.anno.json');pins[str(after.parent/'FireSim.anno.json')]=D(after.parent/'FireSim.anno.json');replacements=0;relocations=[]
 for row in aa:
  if row.get('class')=='firrtl.transforms.BlackBoxInlineAnno' and row.get('name')=='AraBlackbox.sv':
   assert row['text']==original and row['target']=='FireSim.AraBlackbox';row['text']=replacement;replacements+=1
  if row.get('class')=='firrtl.options.TargetDirAnnotation' and row.get('directory')==str(before.parent):row['directory']=str(after.parent);relocations.append('TargetDirAnnotation.directory')
 assert replacements==1
 canonical=lambda rows:collections.Counter(json.dumps(r,sort_keys=True,separators=(',',':')) for r in rows)
 assert canonical(aa)==canonical(bb),(case['target'],'unexpected annotation changes')
 entry=dict(target=case['target'],identical_hardware_definitions=len(am),byte_identical_definitions=raw_identical,annotation_objects=len(aa),exact_resource_replacements=replacements,output_directory_metadata_relocations=relocations,original_receipt_sha256=D(before),closed_resource_receipt_sha256=D(after),module_sha256={n:v['hardware_sha256'] for n,v in am.items()});record['cases'].append(entry);save();print(case['target'],len(am),'hardware definitions identical;',len(aa),'annotations match after one exact source closure',flush=True)
assert len(record['cases'])==4;record['status']='passed_all_four_original_Ara_hardware_and_exact_resource_only_annotation_preservation';save()

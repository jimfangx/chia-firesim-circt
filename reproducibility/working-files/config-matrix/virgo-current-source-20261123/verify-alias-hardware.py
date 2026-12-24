from pathlib import Path
import collections,hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text())
def D(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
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

originals=[]
for p in (base/'current-source-remaining-baseline-20261120').glob('inputs/*/result.json'):
 if load(p).get('target')=='chipyard.VirgoConfig':originals.append(p.parent)
assert len(originals)==1
old_radiance=Path(load(next((base/'radiance-1cd6-native-20261122').glob('rows/*/result.json')))['input_dir'])
fixed_radiance=Path(load(next((base/'radiance-firesim-ram-native-20261122').glob('rows/*/result.json')))['input_dir'])
elab=load(out/'elaboration-verification.json');assert elab['status']=='passed_original_Virgo_current_resource_FireSim_elaboration' and len(elab['cases'])==1;current=Path(elab['cases'][0]['receipt']).parent
pins={str(p):D(p) for p in [Path(__file__),out/'elaboration-verification.json']};record=dict(status='running',input_sha256=pins,pairs=[],scope='Full original Virgo alias input against original Radiance, and full corrected current Virgo against independently audited corrected Radiance. Compare all module/extmodule bodies, types, operations, constants, clocks, ports, instances and annotations; ignore only source locations outside literals and explicit target-directory annotation relocation. No structural/name/boolean normalization or dropped hardware. Existing Radiance repair/source/RAM proofs link the two epochs separately; no new native/SDK/RTL/platform pass inferred.',full_matrix_complete=False)
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'alias-hardware-verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for label,left,right in [('original',old_radiance,originals[0]),('current',fixed_radiance,current)]:
 a,b=[load(p/'result.json') for p in [left,right]];assert a['status']==b['status']=='elaborated';assert a['configs'][:-1]==b['configs'][:-1] and a['configs'][-1]=='chipyard.RadianceClusterConfig' and b['configs'][-1]=='chipyard.VirgoConfig'
 for directory,j in [(left,a),(right,b)]:
  for name,sha in j['products'].items():assert D(directory/name)==sha;pins[str(directory/name)]=sha
  pins[str(directory/'result.json')]=D(directory/'result.json')
 am,bm=modules(left/'FireSim.fir'),modules(right/'FireSim.fir');assert set(am)==set(bm),(label,'module names changed');changed=[n for n in am if am[n]['hardware_sha256']!=bm[n]['hardware_sha256']];assert not changed,(label,'hardware mismatch',changed)
 aa,bb=[load(d/'FireSim.anno.json') for d in [left,right]];relocated=0
 for row in aa:
  if row.get('class')=='firrtl.options.TargetDirAnnotation' and row.get('directory')==str(left):row['directory']=str(right);relocated+=1
 canonical=lambda rows:collections.Counter(json.dumps(r,sort_keys=True,separators=(',',':')) for r in rows);assert canonical(aa)==canonical(bb),(label,'non-directory annotation mismatch')
 record['pairs'].append(dict(epoch=label,module_definitions=len(am),exact_normalized_hardware_definitions=len(am),annotation_objects=len(aa),target_directory_metadata_relocations=relocated,left=str(left),right=str(right),module_sha256={n:v['hardware_sha256'] for n,v in am.items()}));save();print(label,len(am),'definitions and',len(aa),'annotations match',flush=True)
record['status']='passed_both_original_and_current_complete_Virgo_Radiance_alias_hardware_and_annotations';save()

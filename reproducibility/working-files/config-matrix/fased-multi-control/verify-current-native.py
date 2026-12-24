from pathlib import Path
import collections,json,sys
root=Path.cwd();sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/fased-multi-control/typed-validation-current';rows=json.loads((work/'native-results.json').read_text());identical=0;relocated=0;regressions=[];progress=[]
compiler=json.loads((work/'compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
for d in rows:
 assert d['compiler_sha256']==compiler['sha256']
 ref=Path(d['reference_receipt']);assert matrix.digest(ref)==d['reference_receipt_sha256'];before=json.loads(ref.read_text())
 source=Path(d['source_receipt']);assert matrix.digest(source)==d['source_receipt_sha256']
 assert json.loads(source.read_text())['products']==d['inputs']
 for n,h in d['inputs'].items():assert matrix.digest(source.parent/n)==h
 if d['kind']=='progress':
  assert d['returncode']!=0 and not d['timeout'] and 'LoadMem' not in d['stderr_tail']
  assert 'multiple FASED constructors are unsupported' in d['stderr_tail'] or 'multiple TSI constructors are unsupported' in d['stderr_tail']
  progress.append({'target':d['target'],'next_failure':d['stderr_tail'],'receipt_sha256':matrix.digest(work/'progress'/d['name']/'result.json')});continue
 assert d['returncode']==0 and set(before['products'])==set(d['products'])
 pairs=[]
 for name,h in d['products'].items():
  p=work/'regression'/d['name']/'candidate'/name;prior=ref.parent/'candidate'/name
  assert matrix.digest(p)==h and matrix.digest(prior)==before['products'][name]
  if h==before['products'][name]:identical+=1
  else:
   assert name=='firrtl_black_box_resource_files.f',(d['name'],name)
   def contents(q):return [(Path(s).name,matrix.digest(Path(s))) for s in q.read_text().splitlines() if s.strip()]
   assert contents(p)==contents(prior);relocated+=1
 regressions.append({'target':d['target'],'platform':d['platform'],'settings':d['settings'],'receipt_sha256':matrix.digest(work/'regression'/d['name']/'result.json')})
assert len(regressions)==8 and len(progress)==7
record={'passed':True,'compiler_sha256':compiler['sha256'],'successful_production_regressions':len(regressions),'identical_products':identical,'relocated_resource_lists':relocated,'blocked_probes_advancing_beyond_per_model_control_allocation':progress,'regressions':regressions,'full_multiple_fased_supported':False,'full_matrix_complete':False}
(work/'native-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))

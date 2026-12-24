from pathlib import Path
import concurrent.futures, json, os, shutil, sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'memory-regions'
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=root/'.local/goldengate-circt-tests/goldengate-circt'; sha=matrix.digest(compiler); pinned=work/('compiler-'+sha)
if not pinned.exists(): shutil.copy2(compiler,pinned)
assert matrix.digest(pinned)==sha
matrix.write_json(work/'compiler.json',{'path':str(pinned),'sha256':sha})
references=json.loads((base/'multi-uart/regression-results.json').read_text());jobs=[]
for prior in references:
 name=prior['target']+'-'+prior['platform']+'-'+(prior['settings']['memory'] or 'default')
 ref=base/'multi-uart/regressions'/name/'result.json';d=json.loads(ref.read_text());assert d['returncode']==0
 jobs.append(('regression',name,ref,d))
for target,info in json.loads((work/'blocked-sources.json').read_text()).items():
 ref=root/info['receipt'];d=json.loads(ref.read_text());jobs.append(('progress',target,ref,d))
def run(job):
 kind,name,ref,d=job;directory=work/kind/name; source=Path(d.get('input_dir') or Path(d['source_receipt']).parent)
 inputs=d['inputs'];metadata=json.loads((source/'result.json').read_text());assert inputs==metadata['products']
 for n,h in inputs.items(): assert matrix.digest(source/n)==h
 command=list(d['command']);command[0]=str(pinned);command[command.index('--output-dir')+1]=str(directory/'candidate')
 result=matrix.execute(command,directory,7200,dict(os.environ))
 result.update(kind=kind,name=name,compiler_sha256=sha,reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref),
  inputs=inputs,source_receipt=str(source/'result.json'),source_receipt_sha256=matrix.digest(source/'result.json'),target=d['target'],platform=d['platform'],settings=d['settings'])
 if result['returncode']==0:
  products,error=matrix.complete_files(directory/'candidate',d['platform']);assert not error,error;result['products']=products
 matrix.write_json(directory/'result.json',result)
 print(kind,name,result['returncode'],result['stderr_tail'][-350:],flush=True)
 return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: rows=list(pool.map(run,jobs))
matrix.write_json(work/'native-results.json',rows)
assert all(d['returncode']==0 for d in rows if d['kind']=='regression')
assert all(d['returncode']!=0 and not d['timeout'] and 'LoadMem' not in d['stderr_tail'] and ('multiple FASED' in d['stderr_tail'] or 'multiple TSIBridge' in d['stderr_tail'] or 'multiple TSI' in d['stderr_tail'] or 'FASED request limits need a unique retained BridgeIO constructor' in d['stderr_tail']) for d in rows if d['kind']=='progress')

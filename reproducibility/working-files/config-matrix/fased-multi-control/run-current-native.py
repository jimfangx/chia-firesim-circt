from pathlib import Path
import concurrent.futures,json,os,shutil,sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'fased-multi-control/typed-validation-current';work.mkdir(parents=True,exist_ok=True);sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=root/'.local/goldengate-circt-tests/goldengate-circt';h=matrix.digest(compiler);pinned=work/('compiler-'+h)
if not pinned.exists():shutil.copy2(compiler,pinned)
assert matrix.digest(pinned)==h;matrix.write_json(work/'compiler.json',{'path':str(pinned),'sha256':h});jobs=[]
# Compare directly with the preceding allocator compiler's complete products.
for p in (base/'fased-multi-control/regression').glob('*/result.json'):
 d=json.loads(p.read_text());assert d['returncode']==0;jobs.append(('regression',d['name'],p,d,None))
for p in (base/'memory-regions/progress').glob('*/result.json'):
 d=json.loads(p.read_text());jobs.append(('progress',d['name']+'-default',p,d,None))
 if d['target']=='chipyard.QuadChannelRocketConfig':
  for platform,memory in [('corigin','FCFS16GBQuadRank'),('f2','FRFCFS64GBQuadRankLLC4MB'),('nitefury','LBP32R32W')]:
   jobs.append(('progress',d['name']+'-'+platform+'-'+memory,p,d,(platform,memory)))
assert len(jobs)==15

def run(job):
 kind,name,ref,d,override=job;directory=work/kind/name;source=Path(d['source_receipt']).parent
 assert matrix.digest(source/'result.json')==d['source_receipt_sha256']
 for n,x in d['inputs'].items():assert matrix.digest(source/n)==x
 command=list(d['command']);command[0]=str(pinned);command[command.index('--output-dir')+1]=str(directory/'candidate')
 platform=d['platform'];settings=dict(d['settings'])
 if override:
  platform,memory=override;settings['memory']=memory;command[command.index('--platform-config')+1]=memory+'_'+matrix.PLATFORMS[platform]
 result=matrix.execute(command,directory,7200,dict(os.environ));result.update(kind=kind,name=name,target=d['target'],platform=platform,settings=settings,
  compiler_sha256=h,source_receipt=d['source_receipt'],source_receipt_sha256=d['source_receipt_sha256'],inputs=d['inputs'],reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref))
 if result['returncode']==0:
  result['products'],error=matrix.complete_files(directory/'candidate',platform);assert error is None,error
 matrix.write_json(directory/'result.json',result);print(kind,name,result['returncode'],result['stderr_tail'][-300:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
matrix.write_json(work/'native-results.json',rows)
assert all(r['returncode']==0 for r in rows if r['kind']=='regression')
# These remain unsupported; require concrete progress past control allocation.
assert all(r['returncode']!=0 and not r['timeout'] and ('multiple FASED constructors are unsupported' in r['stderr_tail'] or 'multiple TSI constructors are unsupported' in r['stderr_tail']) for r in rows if r['kind']=='progress')

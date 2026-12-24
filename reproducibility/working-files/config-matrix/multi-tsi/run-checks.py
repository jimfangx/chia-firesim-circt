from pathlib import Path
import concurrent.futures,json,os,sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'multi-tsi';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=Path(json.loads((work/'compiler.json').read_text())['path']);jobs=[]
for p in (base/'fased-multi-control/typed-validation-current/regression').glob('*/result.json'):
 d=json.loads(p.read_text());assert d['returncode']==0;jobs.append(('regressions',d['name'],p,d,compiler))
for p in (base/'fased-multi-control/typed-validation-current/progress').glob('*/result.json'):
 d=json.loads(p.read_text())
 if d['target'].startswith('chipyard.MultiSim'):
  jobs.append(('chiplets',d['name'],p,d,compiler))
for name in ['MultiTSI2RocketConfig','MultiTSI4RocketConfig']:
 source=work/'sources'/name;d=json.loads((source/'result.json').read_text());before=work/'before-a816d4f063eb6a7ef0b71aee68b44a6561020621e7efa3c441fe5ba2fa7013f8';jobs.append(('before',name,source/'result.json',d,before))
assert len(jobs)==12

def run(job):
 kind,name,ref,d,tool=job;directory=work/kind/name
 if kind=='before':
  source=ref.parent;inputs=d['products'];cmd=[str(tool),str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(directory/'candidate'),'--compile-baseline','--platform-config','BaseXilinxAlveoU250Config'];target=d['target'];platform='u250';settings={'memory':''}
 else:
  source=Path(d['source_receipt']).parent;inputs=d['inputs'];cmd=list(d['command']);cmd[0]=str(tool);cmd[cmd.index('--output-dir')+1]=str(directory/'candidate');target=d['target'];platform=d['platform'];settings=d['settings']
 for n,h in inputs.items():assert matrix.digest(source/n)==h
 result=matrix.execute(cmd,directory,7200,dict(os.environ));result.update(kind=kind,name=name,target=target,platform=platform,settings=settings,compiler_sha256=matrix.digest(tool),inputs=inputs,source_receipt=str(source/'result.json'),source_receipt_sha256=matrix.digest(source/'result.json'),reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref))
 if result['returncode']==0:
  result['products'],err=matrix.complete_files(directory/'candidate',platform);assert not err,err
 matrix.write_json(directory/'result.json',result);print(kind,name,result['returncode'],result['stderr_tail'][-250:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
matrix.write_json(work/'checks-results.json',rows)
assert all(r['returncode']==0 for r in rows if r['kind']=='regressions')
assert all(r['returncode']!=0 and 'multiple FASED constructors are unsupported' in r['stderr_tail'] for r in rows if r['kind']=='chiplets')
assert all(r['returncode']!=0 and 'multiple TSI constructors are unsupported' in r['stderr_tail'] for r in rows if r['kind']=='before')

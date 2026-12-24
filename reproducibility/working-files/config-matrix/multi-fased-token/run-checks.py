from pathlib import Path
import concurrent.futures,json,os,sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'multi-fased-token';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=Path(json.loads((work/'compiler.json').read_text())['path']);jobs=[]
for receipt in (base/'multi-tsi/regressions').glob('*/result.json'):
 d=json.loads(receipt.read_text());assert d['returncode']==0;jobs.append(('regressions',d['name'],receipt,d,list(d['command']),d['source_receipt'],d['platform'],d['settings']))
for receipt in (base/'multi-tsi/initial-native/rows').glob('*/result.json'):
 d=json.loads(receipt.read_text())
 if d['target'] in ['chipyard.MultiTSI2RocketConfig','chipyard.MultiTSI4RocketConfig'] and ((d['platform']=='corigin' and not d['settings']['memory']) or (d['platform']=='f2' and d['settings']['memory']=='FRFCFS64GBQuadRankLLC4MB')):
  name=d['target']+'-'+d['platform']+'-'+(d['settings']['memory'] or 'default');jobs.append(('regressions',name,receipt,d,list(d['command']),str(Path(d['input_dir'])/'result.json'),d['platform'],d['settings']))
assert len(jobs)==12,len(jobs)
progress=[]
for receipt in (base/'fased-multi-control/typed-validation-current/progress').glob('*/result.json'):
 d=json.loads(receipt.read_text())
 if not d['settings']['memory']:
  for platform,memory in [('u250',''),('f2','FRFCFS64GBQuadRankLLC4MB')]:
   cmd=list(d['command']);cmd[cmd.index('--platform-config')+1]=('_'.join([memory,matrix.PLATFORMS[platform]]) if memory else matrix.PLATFORMS[platform]);name=d['target']+'-'+platform+'-'+(memory or 'default');settings=dict(d['settings'],memory=memory);progress.append(('progress',name,receipt,d,cmd,d['source_receipt'],platform,settings))
 elif d['settings']['memory'] in ['FCFS16GBQuadRank','LBP32R32W']:
  progress.append(('progress',d['name'],receipt,d,list(d['command']),d['source_receipt'],d['platform'],d['settings']))
assert len(progress)==10,len(progress);jobs+=progress

def run(job):
 kind,name,ref,d,cmd,source_receipt,platform,settings=job;directory=work/kind/name;source=Path(source_receipt).parent;meta=json.loads(Path(source_receipt).read_text())
 for n,h in meta['products'].items():assert matrix.digest(source/n)==h
 cmd[0]=str(compiler);cmd[cmd.index('--output-dir')+1]=str(directory/'candidate')
 if kind=='progress':cmd+=['--debug-snapshot-filter=fased-token','--debug-snapshot-filter=fased-host-outstanding']
 result=matrix.execute(cmd,directory,7200,dict(os.environ));result.update(kind=kind,name=name,target=d['target'],platform=platform,settings=settings,compiler_sha256=matrix.digest(compiler),inputs=meta['products'],source_receipt=source_receipt,source_receipt_sha256=matrix.digest(Path(source_receipt)),reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref))
 if result['returncode']==0:
  result['products'],err=matrix.complete_files(directory/'candidate',platform);assert not err,err
 result['debug_snapshots']={p.name:matrix.digest(p) for p in (directory/'candidate').glob('post-*.mlir')}
 matrix.write_json(directory/'result.json',result);print(kind,name,result['returncode'],result['stderr_tail'][-300:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
matrix.write_json(work/'checks-results.json',rows)
assert all(r['returncode']==0 for r in rows if r['kind']=='regressions')
assert all(r['returncode']==1 and 'multiple FASED AW-ingress pipelines are unsupported' in r['stderr_tail'] and len(r['debug_snapshots'])==2 for r in rows if r['kind']=='progress')

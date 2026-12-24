from pathlib import Path
import concurrent.futures,json,os,sys,time
root=Path.cwd();base=root/'.local/config-matrix';w=base/'multi-fased-ddr-mmio';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
while not (w/'build-status.json').exists():time.sleep(2)
assert json.loads((w/'build-status.json').read_text())['returncode']==0
compiler=Path(json.loads((w/'compiler.json').read_text())['path']);jobs=[]
for kind in ['regressions','progress']:
 for ref in (base/'multi-fased-headers/validated'/kind).glob('*/result.json'):
  d=json.loads(ref.read_text());jobs.append((kind,d['name'],ref,d))
assert len(jobs)==22

def run(job):
 kind,name,ref,d=job;directory=w/'validated'/kind/name;meta=json.loads(Path(d['source_receipt']).read_text());source=Path(d['source_receipt']).parent
 for n,h in meta['products'].items():assert matrix.digest(source/n)==h
 cmd=list(d['command']);cmd=[arg for arg in cmd if not arg.startswith('--debug-snapshot-filter=')];cmd[0]=str(compiler);cmd[cmd.index('--output-dir')+1]=str(directory/'candidate')
 if kind=='progress':cmd+=['--debug-snapshot-filter=fased-write-egress','--debug-snapshot-filter=fpga-top']
 result=matrix.execute(cmd,directory,7200,dict(os.environ));result.update(kind=kind,name=name,target=d['target'],platform=d['platform'],settings=d['settings'],compiler_sha256=matrix.digest(compiler),inputs=meta['products'],source_receipt=d['source_receipt'],source_receipt_sha256=matrix.digest(Path(d['source_receipt'])),reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref))
 if result['returncode']==0:
  result['products'],err=matrix.complete_files(directory/'candidate',d['platform']);assert not err,err
 result['debug_snapshots']={p.name:matrix.digest(p) for p in (directory/'candidate').glob('post-*.mlir')};matrix.write_json(directory/'result.json',result);print(kind,name,result['returncode'],result['stderr_tail'][-500:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
matrix.write_json(w/'validated/checks-results.json',rows)
assert all(r['returncode']==0 for r in rows if r['kind']=='regressions')

assert all(r['returncode']==0 for r in rows), [(r['name'],r['stderr_tail']) for r in rows if r['returncode']]

from pathlib import Path
import concurrent.futures,json,os,sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'multi-fased-timing';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=Path(json.loads((work/'compiler.json').read_text())['path']);jobs=[]
for kind in ['regressions','progress']:
 for ref in (base/'multi-fased-egress/validated'/kind).glob('*/result.json'):
  d=json.loads(ref.read_text());jobs.append((kind,d['name'],ref,d))
assert len(jobs)==22

def run(job):
 kind,name,ref,d=job;directory=work/'validated'/kind/name;meta=json.loads(Path(d['source_receipt']).read_text());source=Path(d['source_receipt']).parent
 for n,h in meta['products'].items():assert matrix.digest(source/n)==h
 cmd=list(d['command']);cmd=[arg for arg in cmd if not arg.startswith('--debug-snapshot-filter=')];cmd[0]=str(compiler);cmd[cmd.index('--output-dir')+1]=str(directory/'candidate')
 if kind=='progress':cmd+=['--debug-snapshot-filter=fased-write-egress','--debug-snapshot-filter=fased-read-admission']
 result=matrix.execute(cmd,directory,7200,dict(os.environ));result.update(kind=kind,name=name,target=d['target'],platform=d['platform'],settings=d['settings'],compiler_sha256=matrix.digest(compiler),inputs=meta['products'],source_receipt=d['source_receipt'],source_receipt_sha256=matrix.digest(Path(d['source_receipt'])),reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref))
 if result['returncode']==0:result['products'],err=matrix.complete_files(directory/'candidate',d['platform']);assert not err,err
 result['debug_snapshots']={p.name:matrix.digest(p) for p in (directory/'candidate').glob('post-*.mlir')};matrix.write_json(directory/'result.json',result);print(kind,name,result['returncode'],result['stderr_tail'][-220:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
matrix.write_json(work/'validated/checks-results.json',rows)
assert all(r['returncode']==0 for r in rows if r['kind']=='regressions')
assert all(r['returncode']==1 and ('multiple FASED DRAM timing pipelines are unsupported' if r['settings']['memory'].startswith(('FCFS','FRFCFS')) else 'multiple FASED request-limit MMIO attachments are unsupported') in r['stderr_tail'] and len(r['debug_snapshots'])==(1 if r['settings']['memory'].startswith(('FCFS','FRFCFS')) else 2) for r in rows if r['kind']=='progress')

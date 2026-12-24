from pathlib import Path
import json,resource,subprocess,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
rows=root/'.local/config-matrix/unittest-platforms-20261122/rows'
p=next(p for p in rows.glob('*/result.json') if json.loads(p.read_text())['target'].endswith('.AMBAUnitTestConfig') and json.loads(p.read_text())['platform']=='f2' and json.loads(p.read_text())['status']=='compile_failed' and json.loads(p.read_text())['settings']['prints']=='')
old=json.loads(p.read_text());cmd=list(old['command']);cmd[cmd.index('--output-dir')+1]=str(out/'candidate')
soft,hard=resource.getrlimit(resource.RLIMIT_STACK);new=128*1024*1024
if hard!=resource.RLIM_INFINITY:new=min(hard,new)
resource.setrlimit(resource.RLIMIT_STACK,(new,hard))
start=time.monotonic()
with (out/'run.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record={'command':cmd,'original_failure_receipt':str(p),'original_returncode':old['returncode'],'original_stack_soft_bytes':soft,'diagnostic_stack_soft_bytes':new,'returncode':r.returncode,'seconds':round(time.monotonic()-start,3),'scope':'Diagnostic only: same frozen compiler/source/profile, larger process stack to test whether crash is recursion-depth related. No assertions or target changed. Not a source fix, native support claim or substitute for bounded compiler recursion.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Larger assertion-stack diagnostic terminal',r.returncode,flush=True)

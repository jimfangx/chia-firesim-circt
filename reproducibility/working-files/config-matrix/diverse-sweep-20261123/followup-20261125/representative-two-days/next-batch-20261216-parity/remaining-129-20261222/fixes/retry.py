import sys,copy
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from run import *
data=read(HERE/'manifest.json')
env=dict(os.environ,RISCV=str(ROOT/'.conda-env/riscv-tools'),PATH=str(ROOT/'.conda-env/bin')+':'+str(ROOT/'.conda-env/riscv-tools/bin')+':'+os.environ['PATH'])
def prep(i):
 row=data['tests'][i]
 spec=copy.deepcopy(data['frontends'][row['dependency']])
 d=D/'inputs'/row['dependency']
 spec['directory']=spec['command'][6]=str(d)
 if i>=127:
  jar=LOCAL/'cloned-trace/frontend.jar'
  ref=read(Path(old['inputs'][spec['target']]['directory'])/'result.json')
  require(ref['command'][3]==str(jar) and read(jar.parent/'frontend-build.json')['frontend_sha256']==matrix.digest(jar),jar)
  spec['command'][3]=str(HERE/'classes')+':'+str(jar)
  FRONT['frontend_sha256']=matrix.digest(jar)
  spec['command'][1]='-Xmx12G'
 else:
  runtime=Path(tempfile.mkdtemp(prefix='vexii-'))
  runtime.mkdir(exist_ok=True,mode=0o700)
  env.update(XDG_RUNTIME_DIR=str(runtime),COURSIER_MODE='offline',JAVA_TOOL_OPTIONS='-Dsbt.server.forcestart=true -Dsbt.server.autostart=false -Dsbt.boot.lock=false')
  import run
  run.RUN=D
 status,n=frontend(spec,env)
 print(i,status,n,flush=True)
 return status=='ready'
def attempt(i):
 row=copy.deepcopy(data['tests'][i])
 w=D/('ordered' if i>=127 else '.')/('test-%03d'%i)
 row['work']=str(w)
 cmd=row['argv']
 cmd[5]=str(w/'candidate')
 if i==32:cmd.append('--host-memory-id-reuse=2,7')
 if i!=32:cmd[0]=str(D/'goldengate-circt')
 if i>=127 or 75<=i<=80:
  row['input_dir']=str(D/'direct'/row['dependency'])
  cmd[1]=row['input_dir']+'/FireSim.fir'
  cmd[3]=row['input_dir']+'/FireSim.anno.json'
 n,regions=inspect_inputs(Path(row['input_dir']),row['case']['target'])
 require(n<=row['available_bytes'] and (row['requested_bytes'] in [None,n]),n)
 sha=matrix.digest(Path(cmd[0]))
 print('starting',i,sha,flush=True)
 out=previous['execute'](row,env)
 out.update(index=i,case=row['case'],compiler_sha256=sha,actual_bytes=n,receipt=matrix.digest(Path(row['input_dir'])/'result.json'))
 write(w/'result.json',out)
 print(i,out['status'],out.get('diagnostic'),out['compiler']['stderr_tail'][-400:],flush=True)
if __name__=='__main__':
 for arg in sys.argv[1:]:
  if arg.startswith('p'):prep(int(arg[1:]))
  else:attempt(int(arg))

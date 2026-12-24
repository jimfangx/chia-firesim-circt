from retry import *
from itertools import islice
import re
d=D/'current-source'
classes=d/'classes'
classes.mkdir(parents=True,exist_ok=True)
fs=ROOT/'generators/firechip/chip/src/main/scala'
sources=[fs/'FireSimClonePrototypes.scala',fs/'FireSim.scala',ROOT/'generators/testchipip/src/main/scala/cosim/TraceIO.scala',ROOT/'generators/vexiiriscv/src/main/scala/vexiiriscv/VexiiRiscvBlackbox.scala']
cmd=read(LOCAL/'tacit-canonical-frontend-reproduction-20261123/build-result.json')['command'][:8]
cmd[6]=FRONT['frontend']
subprocess.run(cmd+['-d',str(classes),*map(str,sources)],check=True,cwd=ROOT)
write(d/'source.json',{str(f):matrix.digest(f) for f in sources})
env['VEXIIRISCV_GENERATOR_CLASSPATH']=(D/'vex-build/classpath').read_text()
env['JAVA_TOOL_OPTIONS']='-Djava.io.tmpdir='+str(d)
def body(file):
 with file.open('rb') as f:
  h=hashlib.sha256()
  for line in f:
   if line.startswith((b'  extmodule ',b'  module ')):break
  for line in f:
   h.update(line.split(b' @[',1)[0].rstrip()+b'\n')
  return h.hexdigest()
for i in [75,127,128]:
 row=data['tests'][i]
 spec=data['frontends'][row['dependency']]
 before=D/'direct'/row['dependency']
 out=d/row['dependency']
 cmd=spec['command'].copy()
 cmd[3]=str(classes)+':'+cmd[3]
 cmd[6]=str(out)
 cmd[1]='-Xmx10G'
 result=matrix.execute(cmd,out,450,env)
 write(out/'elaboration.json',result)
 require(result['returncode']==0,result['stderr_tail'][:1200])
 a=read(out/'FireSim.anno.json')
 ref=read(before/'FireSim.anno.json')
 if i==75:
  rtl=next(Path(x['path']) for x in a if x.get('path','').endswith('VexiiRiscvTilelink.v'))
  print('Vexii same RTL',matrix.digest(rtl)==matrix.digest(D/'vex-build/rtl/VexiiRiscvTilelink.v'),flush=True)
  require(matrix.digest(rtl)==matrix.digest(D/'vex-build/rtl/VexiiRiscvTilelink.v'),rtl)
 def ids(ann):
  return Counter((x['class'],x.get('target'),x.get('widgetClass')) for x in ann if 'MemModel' in x['class'] or 'Threading' in x['class'] or 'widgetClass' in x)
 same=body(before/'FireSim.fir')==body(out/'FireSim.fir')
 checks=dict(hardware=same,annotations=ids(a)==ids(ref),regions=capacity(a)==capacity(ref))
 print(row['dependency'],checks,flush=True)
 write(out/'comparison.json',checks)
 require(all(checks.values()),'frontend changed')

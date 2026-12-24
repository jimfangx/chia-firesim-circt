from retry import *
import re
base=ROOT/'generators/firechip/chip/src/main/scala'
build=D/'boom'
classes=build/'classes'
classes.mkdir(exist_ok=True,parents=True)
cmd=read(LOCAL/'tacit-canonical-frontend-reproduction-20261123/build-result.json')['command'][:8]
cmd[6]=FRONT['frontend']
subprocess.run(cmd+['-d',str(classes),str(base/'FireSimClonePrototypes.scala'),str(base/'FireSim.scala')],check=True,cwd=ROOT)
for i in (127,128):
 row=data['tests'][i]
 spec=data['frontends'][row['dependency']]
 d=build/row['dependency']
 cmd=spec['command'].copy()
 cmd[3]=str(classes)+':'+cmd[3]
 cmd[6]=str(d)
 cmd[1]='-Xmx10G'
 result=matrix.execute(cmd,d,600,env)
 write(d/'elaboration.json',result)
 require(result['returncode']==0,result['stderr_tail'][:1500])
 a=read(d/'FireSim.anno.json')
 r=read(D/'inputs'/row['dependency']/'FireSim.anno.json')
 require(capacity(a)==capacity(r),capacity(a))
 def check(ann):
  return Counter((x['class'],x.get('target'),x.get('widgetClass')) for x in ann if 'MemModel' in x['class'] or 'Threading' in x['class'] or 'widgetClass' in x)
 print(i,'annotations equal',check(a)==check(r),'trace',sum(x.get('widgetClass','').endswith('TracerVBridgeModule') for x in a),flush=True)
 require(check(a)==check(r),(check(a)-check(r)).most_common(3))

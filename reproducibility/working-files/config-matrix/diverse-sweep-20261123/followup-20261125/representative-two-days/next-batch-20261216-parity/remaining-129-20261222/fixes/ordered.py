from retry import *
import re
for i in [127,128]:
 row=data['tests'][i]
 d=D/'direct'/row['dependency']
 if not d.exists():(D/'boom'/d.name).rename(d)
 text=(d/'FireSim.fir').read_text()
 for key,prefix in [('trace','traceNodesIn'),('clock','nodeIn')]:
  matches=re.findall(r'connect tio.traces.\x60(\d+)\x60\.'+key+', '+prefix+r'(_\d+)?(?:\.clock)? ',text)
  require(matches==[(str(h),'_'+str(h) if h else '') for h in range(64)],(key,matches[:4],len(matches)))
 del text
 r=read(d/'elaboration.json')
 if not (d/'result.json').exists():
  extra,resources=matrix.snapshot_blackboxes(d)
  for f in ['FireSim.fir','FireSim.anno.json']:extra[f]=matrix.digest(d/f)
  r.update(products=extra,resources=resources,target=row['case']['target'],status='elaborated',configs=r['command'][-1].split(','),input_schema=matrix.INPUT_SCHEMA,frontend_sha256=FRONT['frontend_sha256'],overrides={str(f):matrix.digest(f) for f in (D/'boom/classes').rglob('*.class')})
  write(d/'result.json',r)
 n,regions=inspect_inputs(d,r['target'])
 require(n==row['requested_bytes'],n)
 print(i,n,regions,flush=True)

from common import *
require(not RUN.exists(),'existing results')
cmd=clock['clock']['command'][:6]+[FRONT['frontend'],'-d',str(HERE/'classes'),str(HERE/'Adaptations.scala')]
(HERE/'classes').mkdir(exist_ok=True)
subprocess.run(cmd,check=True)
write(HERE/'adapters.json',dict(command=cmd,classes={str(p.relative_to(HERE)):matrix.digest(p) for p in (HERE/'classes').rglob('*.class')},source=matrix.digest(HERE/'Adaptations.scala')))

from common import *
import subprocess
cmd=read(LOCAL/'cloned-trace/scalac.json')['command'][:6]
jar=next(iter(probes.values()))['command'][3]
(HERE/'classes').mkdir(exist_ok=True)
cmd.extend([jar,'-d',str(HERE/'classes'),str(HERE/'ClockProbe.scala')])
subprocess.run(cmd,check=True)
write(HERE/'clock.json',dict(command=cmd,classes={p.name:matrix.digest(p) for p in (HERE/'classes/configmatrix').glob('*.class')},source=matrix.digest(HERE/'ClockProbe.scala')))

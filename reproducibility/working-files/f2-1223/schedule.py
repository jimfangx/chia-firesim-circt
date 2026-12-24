from common import *
from guard import live,tags
from execute import guard_current
import subprocess
gate=lock('schedule')
children={}
done=set()
while True:
    try:
        for t,p in list(children.items()):
            if p.poll() is not None:
                done.add(t)
                del children[t]
        for t in targets:
            if t in done or t in children:continue
            d=D/t
            if not (d/'status.json').exists():continue
            phase=read(d/'status.json')['phase']
            if phase in ('build_error','run_error','passed'):
                done.add(t)
                continue
            if phase!='image_ready' or not (d/'built.json').exists() or (d/'lease.json').exists():continue
            if len(children)>=3:break
            guard_current()
            hosts=live(targets)
            # Count each reserved slot plus any hosts still shutting down.
            active={tags[n] for n in children}
            reserved=len(children)+sum(v['tag'] not in active for v in hosts.values())
            if reserved>=3 or len(hosts)>=3:break
            print(now(),'dispatch',t,flush=True)
            with (d/'runtime.log').open('a') as log:
                children[t]=subprocess.Popen([sys.executable,'-u',str(D/'execute.py'),t],stdout=log,stderr=subprocess.STDOUT)
        if len(done)==len(targets) and not children:
            result={t:read(D/t/'status.json') for t in targets}
            write(D/'queue-finished.json',result)
            break
        write(D/'schedule-status.json',dict(time=now(),active=list(children),done=sorted(done)))
    except Exception:traceback.print_exc()
    time.sleep(15)

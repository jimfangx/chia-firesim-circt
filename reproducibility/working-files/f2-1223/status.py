from common import *
from guard import live,tags
from execute import guard_current
result={}
for t in targets:
    d=D/t
    r=read(d/'status.json')
    if (d/'buildbitstream.log').exists():
        log=(d/'buildbitstream.log').read_text(errors='replace')
        msg=[l for l in log.splitlines() if l.startswith('[localhost] out: ') and any(k in l for k in ('Starting ','Completed ','Finished ','ERROR:', 'Running ','Phase ', 'synth_design completed','route_design completed','write_bitstream completed')) and '#' not in l[:21]]
        if msg:r['last_build_message']=msg[-1][:200]
    if (d/'cleanup.json').is_file():r['cleanup']=read(d/'cleanup.json')
    result[t]=r
hosts=live(targets)
try:guard_current();guard='current'
except Exception:guard='finished' if (D/'cleanup-verified.json').exists() else 'stale'
print(json.dumps(dict(time=now(),guard=guard,owned_f2=hosts,targets=result),indent=2))

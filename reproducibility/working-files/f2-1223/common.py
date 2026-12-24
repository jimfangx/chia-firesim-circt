from pathlib import Path
import datetime, json, os, sys, time, yaml, fcntl, re, shutil, traceback
D=Path(__file__).resolve().parent
repo=D.parents[1]
source=D.parent/'config-matrix/f2-runtime-audit-20261223'
tools=repo/'automation/chia_firesim_circt'
sys.path.insert(0,str(tools))
import run_f2 as fs
recipes=tools/'selected_config_build_recipes.yaml'
deploy=repo/'sims/firesim/deploy'
targets=['rocket','megaboomv3','shuttle','saturn_shuttle']
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(path):return json.loads(path.read_text())
def write(path, data):
    tmp=path.with_name('.'+path.name+str(os.getpid())+'.tmp')
    tmp.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    tmp.replace(path)
def lock(name):
    f=(D/(name+'.lock')).open('a')
    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    return f
def design(t):
    info=read(source/(t+'.json'))
    m=read(Path(info['reference']))
    assert m['recipe']==yaml.safe_load(recipes.read_text())[m['recipe_name']]
    sv=source/t/'FireSim-generated.sv'
    assert fs.record(sv)['sha256']==info['current_rtl']
    return dict(recipe=m['recipe'],recipe_name=m['recipe_name'],circt_rtl=sv,config=yaml.safe_load((tools/'verification.yaml').read_text()))
def state(t,phase,**k):
    p=D/t/'status.json'
    data=read(p) if p.exists() else {}
    data.update(target=t,phase=phase,updated=now(),**k)
    write(p,data)
    print(now(),t,phase,flush=True)

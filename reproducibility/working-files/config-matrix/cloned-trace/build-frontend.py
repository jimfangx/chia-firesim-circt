from pathlib import Path
import sys,shutil,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/cloned-trace';sys.path.insert(0,str(r/'automation/config_matrix'));from frontend_overlay import overlay
selected=w/'selected-classes';selected.mkdir(exist_ok=True)
for p in (w/'classes/chipyard/config').iterdir():
 if p.name.startswith(('WithTraceIO','WithNoTraceIO')):
  d=selected/'chipyard/config'/p.name;d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
assert len(list(selected.rglob('*.class')))==6
frontend=r/'.local/config-matrix/multi-tsi/frontend.jar';cmd=[str(r/'.conda-env/lib/jvm/bin/java'),'-Xmx2G','-cp',str(w/'probe-classes')+':'+str(selected)+':'+str(frontend),'CheckClonedTrace','--expect-fixed']
with (w/'selected-parameters.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'selected-parameters.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode),indent=2)+'\n');print('selected classes parameter checks',p.returncode,flush=True);assert p.returncode==0
overlay(frontend,selected,w/'frontend.jar',w/'frontend-build.json')

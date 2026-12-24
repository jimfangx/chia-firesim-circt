from pathlib import Path
import json,subprocess,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
while not (out/'build-result.json').exists():time.sleep(10)
assert json.loads((out/'build-result.json').read_text())['returncode']==0
for script,args in [('focused.py',['v1']),('probe.py',[]),('replay.py',[])]:
 with (out/(script+'.log')).open('w') as log:
  result=subprocess.run(['python3','-u',str(out/script),*args],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert result.returncode==0,script+' failed; inspect retained log'
 print(script+' completed',flush=True)

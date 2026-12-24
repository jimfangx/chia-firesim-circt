from pathlib import Path
import json,hashlib,subprocess
w=Path(__file__).resolve().parent; compiler=json.loads((w/'compiler.json').read_text());image=compiler['path'];assert hashlib.sha256(Path(image).read_bytes()).hexdigest()==compiler['sha256']
old=json.loads((w.parent/'radiance-const-aggregate/whole-replays.json').read_text());results=[]
for case in old['cases']:
 if not case['case'].startswith('gpio-'):continue
 command=case['command'].copy();command[0]=image;command[command.index('--output-dir')+1]=str(w/case['case']);command=[x for x in command if x!='--debug-snapshot-filter=post-autocounter'];command.append('--debug-snapshot-filter=post-fame-uart-control')
 with (w/(case['case']+'.log')).open('w')as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 results.append({'case':case['case'],'command':command,'returncode':p.returncode});(w/'replays.json').write_text(json.dumps({'compiler_sha256':compiler['sha256'],'cases':results},indent=2)+'\n');print(case['case'],p.returncode,flush=True)

from pathlib import Path
import datetime,hashlib,json,subprocess,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar'
while not (w/'named-source-cache-reuse.json').exists():time.sleep(2)
seed=json.loads((w/'named-source-cache-reuse.json').read_text());meta=json.loads((w/'compiler.json').read_text());assert hashlib.sha256(Path(meta['path']).read_bytes()).hexdigest()==meta['sha256']
command=json.loads((root/'.local/config-matrix/multi-fased-host/named-survey-command.json').read_text());command[command.index('--compiler')+1]=meta['path'];command[command.index('--output')+1]='.local/config-matrix/baseline-corigine-fased-xbar-current';(w/'named-survey-command.json').write_text(json.dumps(command,indent=2)+'\n')
(w/'named-survey-launch.json').write_text(json.dumps({'launched_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_cache_receipts':len(seed['source_receipts']),'compiler_sha256':meta['sha256'],'command':command},indent=2)+'\n')
print('launching all 224 eligible named targets',flush=True)
with (w/'named-survey.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'named-survey-terminal.json').write_text(json.dumps({'returncode':r.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n');raise SystemExit(r.returncode)

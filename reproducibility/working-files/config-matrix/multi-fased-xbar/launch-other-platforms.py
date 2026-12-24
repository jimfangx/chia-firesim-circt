from pathlib import Path
import datetime,hashlib,json,os,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';seed=json.loads((w/'named-source-cache-reuse.json').read_text());output=root/'.local/config-matrix/baseline-other-platforms-fased-xbar-current';rows=[]
for r in seed['source_receipts']:
 source=Path(r['destination']);dest=output/'inputs'/r['identity'];dest.mkdir(parents=True)
 # The completed seed already verified every product hash. These are links to
 # those exact frozen inodes; compiler rows and products are never copied.
 for name in list(r['products'])+['result.json','stdout.log','stderr.log']:
  p=source/name
  if not p.is_file():continue
  assert p.resolve().is_relative_to(source.resolve());q=dest/name;q.parent.mkdir(parents=True,exist_ok=True);os.link(p,q);assert p.stat().st_ino==q.stat().st_ino and p.stat().st_dev==q.stat().st_dev
 rows.append({'target':r['target'],'identity':r['identity'],'source':str(source),'destination':str(dest),'products':r['products']})
(w/'other-platform-source-cache-reuse.json').write_text(json.dumps({'seed_verification':str(w/'named-source-cache-reuse.json'),'seed_verification_sha256':hashlib.sha256((w/'named-source-cache-reuse.json').read_bytes()).hexdigest(),'scope':'Exact hardlinks to every previously hash-verified source inode; no compiler rows or final products copied. All eligible named targets remain selected, including prior failures.','source_receipts':rows},indent=2)+'\n')
meta=json.loads((w/'compiler.json').read_text());assert hashlib.sha256(Path(meta['path']).read_bytes()).hexdigest()==meta['sha256'];command=json.loads((w/'named-survey-command.json').read_text());i=command.index('--platform');del command[i:i+2];command[command.index('--output')+1]=str(output);platforms=['u200','u250','u280','vcu118','f2','f1','nitefury','vitis','v80']
for p in platforms:command+=['--platform',p]
(w/'other-platform-survey-command.json').write_text(json.dumps(command,indent=2)+'\n');(w/'other-platform-survey-launch.json').write_text(json.dumps({'launched_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'platforms':platforms,'named_targets':224,'selected_baseline_cells':2016,'jobs':1,'compiler_sha256':meta['sha256'],'source_cache_receipts':len(rows)},indent=2)+'\n');print('launching all 224 eligible named targets on nine other platforms, one worker',flush=True)
with (w/'other-platform-survey.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'other-platform-survey-terminal.json').write_text(json.dumps({'returncode':r.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n');raise SystemExit(r.returncode)

from pathlib import Path
import json,hashlib,subprocess,datetime,os,shutil,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-engine-free';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();source=r/'.local/config-matrix/trace-visibility-inventory-v2-20261120/inventory.json';m=json.loads(source.read_text());large={'chipyard.Cloned64RocketConfig','chipyard.Cloned64MegaBoomV3Config','chipyard.Cloned64MegaBoomV4Config','firechip.chip.Native64MegaBoomFAME5AuditConfig'};eligible=[t for t in m['targets'] if t['eligibility']!='excluded'];assert large<={t['name'] for t in eligible};regular=[t for t in eligible if t['name'] not in large];heavy=[t for t in eligible if t['name'] in large];excluded=[t for t in m['targets'] if t['eligibility']=='excluded'];m['targets']=regular+heavy+excluded;m['scheduling']={'regular_targets':len(regular),'large_targets':[t['name'] for t in heavy],'note':'Single-worker baseline visits all eligible targets; large64-core designs run last. No eligibility or timeout changes.'};m['parent_inventory']={'path':str(source),'sha256':sha(source)};inventory=w/'baseline-priority-inventory.json';inventory.write_text(json.dumps(m,indent=2)+'\n');record=json.loads((w/'matrix-start.json').read_text());first=record['commands'][0];binary=Path(first[first.index('--compiler')+1]);assert sha(binary)==record['compiler_sha256'];out=r/'.local/config-matrix/vitis-current-baseline-20261120';sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
roots=['current-source-baseline-20261120','current-source-remaining-baseline-20261120','vitis-engine-free-before-20261120','vitis-engine-free-no-memory-20261120','vitis-engine-free-matrix-20261120'];seeded=[]
for target in eligible:
 key=matrix.input_identity(m,target)
 for root in roots:
  old=r/'.local/config-matrix'/root/'inputs'/key
  if not (old/'result.json').exists():continue
  receipt=json.loads((old/'result.json').read_text())
  if receipt['status']!='elaborated':continue
  assert receipt['target']==target['name'] and receipt['configs']==target['configs']
  for p,h in receipt['products'].items():assert sha(old/p)==h,p
  dest=out/'inputs'/key
  if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(old,dest,copy_function=os.link)
  for p,h in receipt['products'].items():assert sha(dest/p)==h,p
  seeded.append({'target':target['name'],'source_receipt':str(old/'result.json'),'source_receipt_sha256':sha(old/'result.json')});break
cmd=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(inventory),'--compiler',str(binary),'--output',str(out),'--platform','vitis','--baseline','--jobs','1','--java-heap','6G','--elaboration-timeout','900','--compile-timeout','7200'];proof={'command':cmd,'compiler_sha256':sha(binary),'frontend_sha256':m['frontend_sha256'],'inventory_sha256':sha(inventory),'seeded_inputs':seeded,'planned_cells':len(eligible),'scheduling':m['scheduling'],'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'baseline-launch.json').write_text(json.dumps(proof,indent=2)+'\n');print('Starting Vitis baseline:',len(eligible),'eligible targets,',len(seeded),'verified frontend caches;',len(large),'large designs run last',flush=True)
with (w/'baseline.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof.update(returncode=p.returncode,compiler_preserved=sha(binary)==record['compiler_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'baseline-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Vitis current baseline terminal',p.returncode,flush=True)

from pathlib import Path
import datetime,json,shutil,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
inventory=r/'.local/config-matrix/host-id-reuse-inventory-v2-20261120/inventory.json';manifest=json.loads(inventory.read_text());available=json.loads((w/'available-current-frontend-caches.json').read_text());assert available['inventory_sha256']==matrix.digest(inventory);out=r/'.local/config-matrix/current-frontend-cached-baseline-20261120';compiler=json.loads((w/'compiler.json').read_text());runner=r/'automation/config_matrix/extended_matrix.py'
# The giant cloned64 BOOM has its own confirmed-live baseline invocation.
# Defer that duplicate while exercising the other exact-identity cached inputs.
targets=[name for name in available['targets'] if name!='chipyard.Cloned64MegaBoomV4Config'];copies=[]
for name in targets:
 source_receipt=Path(available['targets'][name][0]);source=source_receipt.parent;row=json.loads(source_receipt.read_text());assert row['status']=='elaborated';target=next(t for t in manifest['targets'] if t['name']==name);assert source.name==matrix.input_identity(manifest,target);assert all(matrix.digest(source/p)==h for p,h in row['products'].items());dest=out/'inputs'/source.name;dest.mkdir(parents=True,exist_ok=True)
 for relative in list(row['products'])+['result.json']:
  p=dest/relative;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/relative,p)
 assert all(matrix.digest(dest/p)==h for p,h in row['products'].items());copies.append({'target':name,'source_receipt':str(source_receipt),'source_receipt_sha256':matrix.digest(source_receipt),'destination':str(dest),'products':row['products']})
cmd=[sys.executable,str(runner),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--compile-timeout','1800']
for name in targets:cmd+=['--target',name]
record={'command':cmd,'compiler':compiler,'runner_sha256':matrix.digest(runner),'inventory_sha256':matrix.digest(inventory),'planned_cells':len(targets)*10,'copies':copies,'deferred_duplicate':'chipyard.Cloned64MegaBoomV4Config; existing baseline session44858 remains live, no exclusion.','started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};matrix.write_json(w/'cached-baseline-launch.json',record)
with(w/'cached-baseline.log').open('w') as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
record.update(returncode=run.returncode,runner_unchanged=matrix.digest(runner)==record['runner_sha256'],inventory_unchanged=matrix.digest(inventory)==record['inventory_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());matrix.write_json(w/'cached-baseline-terminal.json',record);print('Current compiler cached-input baseline',run.returncode,flush=True)

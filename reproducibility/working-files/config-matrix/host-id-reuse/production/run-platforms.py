from pathlib import Path
import datetime,json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
compiler=json.loads((w/'compiler.json').read_text());out=r/'.local/config-matrix/host-id-reuse-platforms-20261120';inventory=r/'.local/config-matrix/host-id-reuse-inventory-v2-20261120/inventory.json';runner=r/'automation/config_matrix/extended_matrix.py';assert matrix.digest(compiler['path'])==compiler['sha256'];assert inventory.exists()
cmd=[sys.executable,str(runner),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--compile-timeout','1800']
for target in ['chipyard.RocketConfig','chipyard.QuadChannelRocketConfig']:cmd+=['--target',target]
for memory in ['FRFCFS16GBQuadRankBankedLLC4MB','FRFCFS64GBQuadRankBankedLLC4MB']:cmd+=['--axis','memory='+memory]
for value in ['idbits=4,flight=8','idbits=0,flight=2','idbits=2,flight=7']:cmd+=['--axis','host_id_reuse='+value]
record={'command':cmd,'compiler':compiler,'runner_sha256':matrix.digest(runner),'inventory_sha256':matrix.digest(inventory),'planned_cells':120,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};matrix.write_json(w/'platforms-launch.json',record)
with(w/'platforms.log').open('w') as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
record.update(returncode=run.returncode,runner_unchanged=matrix.digest(runner)==record['runner_sha256'],inventory_unchanged=matrix.digest(inventory)==record['inventory_sha256'],compiler_unchanged=matrix.digest(compiler['path'])==compiler['sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());matrix.write_json(w/'platforms-terminal.json',record);print('Host ID reuse platform matrix',run.returncode,flush=True)

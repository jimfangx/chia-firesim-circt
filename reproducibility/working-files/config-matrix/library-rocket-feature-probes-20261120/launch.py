from pathlib import Path
import json,subprocess,hashlib
from datetime import datetime,timezone
R=Path('/scratch/jfx/fsim-circt');O=Path(__file__).resolve().parent;compiler=json.loads((R/'.local/config-matrix/dmi-bridge/integration/compiler.json').read_text());inv=R/'.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json';targets=['freechips.rocketchip.system.RoccExampleConfig','freechips.rocketchip.system.ClusterConfig'];cmd=['python3',str(R/'automation/config_matrix/library_matrix.py'),'run','--inventory',str(inv),'--compiler',compiler['path'],'--output',str(O),'--baseline','--platform','f2','--jobs','1','--java-heap','8G','--elaboration-timeout','7200','--compile-timeout','7200']
for n in targets:cmd+=['--target',n]
record={'command':cmd,'compiler':compiler,'targets':targets,'planned_rows':2,'started_utc':datetime.now(timezone.utc).isoformat(),'scope':'Front-load custom RoCC/blackbox and hierarchical-cluster candidates while the full baseline progresses. These cells overlap the 190-cell selection and must be counted once. Uses the normal serialized frontend path.','full_matrix_complete':False};(O/'launch.json').write_text(json.dumps(record,indent=2)+'\n')
with (O/'run.log').open('w') as f:r=subprocess.run(cmd,cwd=R,stdout=f,stderr=subprocess.STDOUT)
record.update(returncode=r.returncode,completed_utc=datetime.now(timezone.utc).isoformat());(O/'terminal.json').write_text(json.dumps(record,indent=2)+'\n');print('Library feature probes terminal',r.returncode,flush=True);raise SystemExit(r.returncode)

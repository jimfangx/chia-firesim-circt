from pathlib import Path
import json,subprocess,shutil
r=Path.cwd();p=r/'.local/config-matrix/current-cva6-coverage';d=json.loads((p/'coverage.json').read_text());w=r/'.local/config-matrix/fpga-managed-widget-headers';shutil.copy2(p/'coverage.json',w/'coverage-before.json');roots=sorted({str(Path(x['receipt']).parent.parent.parent) for c in d['evidence'] for x in c.get('receipts',[])});cmd=['python3','automation/config_matrix/report.py','--inventory',d['inventory'],'--compiler',d['compiler'],'--output',str(p)]
for root in roots:cmd+=['--results',root]
with (w/'coverage-refresh.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print('coverage report returncode',p.returncode,'(1 means incomplete)');assert p.returncode in [0,1]
print(json.loads((r/'.local/config-matrix/current-cva6-coverage/coverage.json').read_text())['counts'],flush=True)

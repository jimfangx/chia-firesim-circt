from pathlib import Path
import csv, json, sys, yaml, hashlib
D=Path(__file__).resolve().parent
root=D.parents[2]
tools=root/'automation/chia_firesim_circt'
sys.path.insert(0,str(tools))
from run_f2 import prepare,record
read=lambda f:json.loads(f.read_text())
recipes=yaml.safe_load((tools/'selected_config_build_recipes.yaml').read_text())
with (D/'linux-passes.csv').open() as f:runs=list(csv.DictReader(f))
data=[]
for key in ('rocket','megaboomv3','shuttle','saturn_shuttle'):
 info=read(D/(key+'.json'))
 m=read(Path(info['reference']))
 assert recipes[m['recipe_name']]==m['recipe'] and info['returncode']==0
 old=next((tools/'logs/verification').glob('20261103*/firesim/'+key+'/firesim'))
 archive=read(old/'frozen-inputs.json')
 agfi=read(old/'build-receipt.json')['agfi']
 assert archive['candidate_rtl']['sha256']==m['circt_inventory']['FireSim-generated.sv']['sha256']
 hit,=[r for r in runs if r['agfi']==agfi and r['recipe']==archive['quintuplet']]
 dest=D/'prepared'/key
 design={'recipe':m['recipe'],'recipe_name':m['recipe_name'],'circt_rtl':D/key/'FireSim-generated.sv'}
 frozen=prepare(root,key,dest,design) if not dest.exists() else read(dest/'frozen-inputs.json')
 assert frozen['quintuplet']==archive['quintuplet'] and info['current_rtl']==frozen['candidate_rtl']['sha256']
 assert all(record(f['path'])==f for f in frozen['files'])
 data.append(dict(target=hit['target'],archived_run=hit['timestamp'],archived_agfi=agfi,archived_rtl=archive['candidate_rtl']['sha256'],current_rtl=info['current_rtl'],rtl_match=info['matches']['FireSim-generated.sv'],header_match=info['matches']['FireSim-generated.const.h'],prepared=str(dest/'frozen-inputs.json'),current_hardware_test='not run'))
 print(key,hit['target'],len(frozen['files']),'files verified',data[-1]['rtl_match'])
with (D/'preflight.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)

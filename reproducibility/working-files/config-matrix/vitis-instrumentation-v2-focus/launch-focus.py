from pathlib import Path
import datetime,json,hashlib,os,shutil,subprocess
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2-focus';out=r/'.local/config-matrix/vitis-instrumentation-v2-focus-matrix-20261120';inventory=r/'.local/config-matrix/current-source-inventory-20261120/baseline-inventory.json';m=json.loads(inventory.read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
record=json.loads((r/'.local/config-matrix/vitis-instrumentation-v2/matrix-start.json').read_text());first=record['commands'][0];binary=Path(first[first.index('--compiler')+1]);assert sha(binary)==record['compiler_sha256']
import sys;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
targets={t['name']:t for t in m['targets']};seeded=[]
for name in ['chipyard.AES256ECBRocketConfig','chipyard.CVA6Config','chipyard.AsyncResetRocketConfig']:
 key=matrix.input_identity(m,targets[name]);old=r/'.local/config-matrix/current-source-baseline-20261120/inputs'/key;receipt=json.loads((old/'result.json').read_text());assert receipt['status']=='elaborated' and receipt['target']==name and receipt['configs']==targets[name]['configs']
 for p,h in receipt['products'].items():assert sha(old/p)==h,p
 dest=out/'inputs'/key
 if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(old,dest,copy_function=os.link)
 for p,h in receipt['products'].items():assert sha(dest/p)==h,p
 seeded.append({'target':name,'original_receipt':str(old/'result.json'),'receipt_sha256':sha(old/'result.json'),'destination':str(dest)})
common=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(inventory),'--compiler',str(binary),'--output',str(out),'--platform','vitis','--baseline','--jobs','1','--java-heap','4G','--elaboration-timeout','900','--compile-timeout','7200']
aes=['--target','chipyard.AES256ECBRocketConfig'];commands=[common+aes+sum((['--axis','memory='+value] for value in ['', 'FCFS16GBQuadRank','FRFCFS16GBQuadRankLLC4MB','LBP32R32W']),[])]
for axis,value in [('counter','WithAutoCounterPrintf'),('prints','WithPrintfSynthesis'),('ila','WithAutoILA_ILADepth1024'),('asserts','WithSynthAsserts'),('counter','WithAutoCounter')]:commands.append(common+aes+['--axis',axis+'='+value])
commands.append(common+['--target','chipyard.CVA6Config','--target','chipyard.AsyncResetRocketConfig'])
proof={'commands':commands,'compiler_sha256':sha(binary),'frontend_sha256':m['frontend_sha256'],'inventory_sha256':sha(inventory),'seeded_inputs':seeded,'planned_cells':11,'whole_matrix_complete':False,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'focus-launch.json').write_text(json.dumps(proof,indent=2)+'\n');runs=[]
for i,cmd in enumerate(commands):
 with (w/('focus-wave-'+str(i)+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':cmd,'returncode':p.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()});(w/'focus-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Vitis focus wave',i,'terminal',p.returncode,flush=True)
print('Focused Vitis cells finished; failures remain evidence and require fixes.',flush=True)

from pathlib import Path
import datetime, json, os, shutil, subprocess, sys
ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
inventory=ROOT/'.local/config-matrix/gpio-peekpoke-frontend/inventory.json'
m=json.loads(inventory.read_text());compiler=json.loads((work/'compiler.json').read_text())
assert matrix.digest(compiler['path'])==compiler['sha256']
for p,h in m['sources'].items():assert matrix.digest(ROOT/p)==h,p
out=ROOT/'.local/config-matrix/gpio-native-mmio-strict-platforms-20261120'
target=next(t for t in m['targets']if t['name']=='chipyard.GPIORocketConfig')
key=matrix.input_identity(m,target)
old=ROOT/'.local/config-matrix/gpio-peekpoke-before-native-20261120/inputs'/key
receipt=json.loads((old/'result.json').read_text());assert receipt['status']=='elaborated'
for p,h in receipt['products'].items():assert matrix.digest(old/p)==h
dest=out/'inputs'/key
if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(old,dest,copy_function=os.link)
for p,h in receipt['products'].items():assert matrix.digest(dest/p)==h
common=['python3',str(ROOT/'automation/config_matrix/matrix.py'),'run','--inventory',str(inventory),
        '--compiler',compiler['path'],'--output',str(out),'--target',target['name'],'--baseline','--jobs','1',
        '--java-heap','6G','--elaboration-timeout','900','--compile-timeout','7200']
commands=[common+['--axis','memory=','--axis','memory=FCFS16GBQuadRank','--axis','memory=FRFCFS16GBQuadRankLLC4MB']]
for axis,value in [('counter','WithAutoCounter'),('counter','WithAutoCounterPrintf'),('asserts','WithSynthAsserts'),
                   ('prints','WithPrintfSynthesis'),('ram','WithMultiCycleRamModels'),('threading','WithModelMultiThreading'),
                   ('ila','WithAutoILA_ILADepth1024')]:
 commands.append(common+['--platform','u250','--platform','vitis','--axis',axis+'='+value])
matrix.write_json(work/'platform-matrix-launch.json',{'commands':commands,'compiler_sha256':compiler['sha256'],
 'frontend_sha256':m['frontend_sha256'],'inventory_sha256':matrix.digest(inventory),'seed_receipt':str(old/'result.json'),
 'seed_receipt_sha256':matrix.digest(old/'result.json'),'planned_cells':44,'full_matrix_complete':False,
 'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
runs=[]
for i,cmd in enumerate(commands):
 with(work/('platform-wave-'+str(i)+'.log')).open('w')as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':cmd,'returncode':result.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 matrix.write_json(work/'platform-matrix-runs.json',runs);print('GPIO platform/profile wave',i,result.returncode,flush=True)
assert matrix.digest(compiler['path'])==compiler['sha256']
print('GPIO focused platform matrix finished',flush=True)

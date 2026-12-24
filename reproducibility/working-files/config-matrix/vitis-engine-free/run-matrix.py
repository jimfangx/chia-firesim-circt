from pathlib import Path
import json,hashlib,shutil,os,subprocess,datetime,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-engine-free';out=r/'.local/config-matrix/vitis-engine-free-matrix-20261120';inventory=r/'.local/config-matrix/trace-visibility-inventory-20261120/inventory.json';m=json.loads(inventory.read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
native=r/'.local/goldengate-circt-tests/goldengate-circt';h=sha(native);assert h==build['binary_sha256'][str(native)];binary=w/('compiler-'+h)
if not binary.exists():shutil.copy2(native,binary)
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
seeded=[]
for name in ['chipyard.RocketConfig__NoTraceIO','firechip.chip.FireSimCIRCTInstrumentedRocketConfig__NoTraceIO']:
 target=next(t for t in m['targets'] if t['name']==name);key=matrix.input_identity(m,target);old=r/'.local/config-matrix/vitis-engine-free-before-20261120/inputs'/key;receipt=json.loads((old/'result.json').read_text());assert receipt['status']=='elaborated' and receipt['configs']==target['configs']
 for p,digest in receipt['products'].items():assert sha(old/p)==digest
 dest=out/'inputs'/key
 if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(old,dest,copy_function=os.link)
 for p,digest in receipt['products'].items():assert sha(dest/p)==digest
 seeded.append({'target':name,'source_receipt':str(old/'result.json'),'source_receipt_sha256':sha(old/'result.json')})
common=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(inventory),'--compiler',str(binary),'--output',str(out),'--platform','vitis','--baseline','--jobs','1','--java-heap','6G','--elaboration-timeout','900','--compile-timeout','7200']
profiles=['--axis','memory=','--axis','memory=FCFS16GBQuadRank','--axis','memory=FRFCFS16GBQuadRankLLC4MB'];stock=['--target','firechip.chip.FireSimCIRCTInstrumentedRocketConfig__NoTraceIO']
commands=[common+['--target','chipyard.RocketConfig__NoTraceIO']+profiles,common+stock+profiles+['--axis','counter=WithAutoCounter','--axis','asserts=WithSynthAsserts'],common+stock+['--axis','counter=WithAutoCounterPrintf','--axis','asserts=WithSynthAsserts']]
proof={'commands':commands,'compiler_sha256':h,'frontend_sha256':m['frontend_sha256'],'inventory_sha256':sha(inventory),'seeded_inputs':seeded,'planned_cells':7,'full_matrix_complete':False,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'matrix-start.json').write_text(json.dumps(proof,indent=2)+'\n');runs=[]
for i,cmd in enumerate(commands):
 with (w/('matrix-wave-'+str(i)+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':cmd,'returncode':p.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()});(w/'matrix-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Engine selection wave',i,p.returncode,flush=True)
assert sha(binary)==h;print('Engine selection matrix finished',flush=True)

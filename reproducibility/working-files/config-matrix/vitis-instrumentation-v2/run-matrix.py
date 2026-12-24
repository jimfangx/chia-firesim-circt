from pathlib import Path
import datetime,hashlib,json,os,shutil,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2';out=r/'.local/config-matrix/vitis-instrumentation-v2-matrix-20261120';inventory=r/'.local/config-matrix/current-source-inventory-20261120/baseline-inventory.json';m=json.loads(inventory.read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
native=r/'.local/goldengate-circt-tests/goldengate-circt';assert sha(native)==build['binary_sha256'][str(native)];binary=w/('compiler-'+sha(native))
if not binary.exists():shutil.copy2(native,binary)
assert sha(binary)==sha(native)
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
seeded=[]
for name in ['chipyard.AES256ECBRocketConfig','firechip.chip.FireSimCIRCTInstrumentedRocketConfig']:
 target=next(t for t in m['targets'] if t['name']==name);key=matrix.input_identity(m,target)
 for root in ['vitis-instrumentation-matrix-20261120','current-source-baseline-20261120','current-source-remaining-baseline-20261120']:
  old=r/'.local/config-matrix'/root/'inputs'/key
  if not (old/'result.json').exists():continue
  receipt=json.loads((old/'result.json').read_text())
  if receipt['status']!='elaborated':continue
  assert receipt['target']==name and receipt['configs']==target['configs']
  for p,h in receipt['products'].items():assert sha(old/p)==h,p
  dest=out/'inputs'/key
  if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(old,dest,copy_function=os.link)
  for p,h in receipt['products'].items():assert sha(dest/p)==h
  seeded.append({'target':name,'receipt':str(old/'result.json'),'sha256':sha(old/'result.json')});break
common=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(inventory),'--compiler',str(binary),'--output',str(out),'--platform','vitis','--baseline','--jobs','1','--java-heap','6G','--elaboration-timeout','900','--compile-timeout','7200']
aes=['--target','chipyard.AES256ECBRocketConfig'];stock=['--target','firechip.chip.FireSimCIRCTInstrumentedRocketConfig']
commands=[common+aes+['--axis','asserts=WithSynthAsserts','--axis','memory=','--axis','memory=FCFS16GBQuadRank','--axis','memory=FRFCFS16GBQuadRankLLC4MB'],common+stock+['--axis','counter=WithAutoCounter','--axis','asserts=WithSynthAsserts','--axis','memory=','--axis','memory=FCFS16GBQuadRank','--axis','memory=FRFCFS16GBQuadRankLLC4MB']]
proof={'commands':commands,'compiler_sha256':sha(binary),'frontend_sha256':m['frontend_sha256'],'inventory_sha256':sha(inventory),'seeded_inputs':seeded,'planned_cells':6,'full_matrix_complete':False,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'matrix-start.json').write_text(json.dumps(proof,indent=2)+'\n');runs=[]
for i,cmd in enumerate(commands):
 with (w/('matrix-wave-'+str(i)+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':cmd,'returncode':p.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()});(w/'matrix-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('Instrumentation wave',i,p.returncode,flush=True)
assert sha(binary)==proof['compiler_sha256'];print('Instrumentation matrix finished',flush=True)

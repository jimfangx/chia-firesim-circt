from pathlib import Path
import datetime,hashlib,json,os,shutil,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-ddr';out=r/'.local/config-matrix/vitis-ddr-matrix-20261120';inventory=r/'.local/config-matrix/current-source-inventory-20261120/baseline-inventory.json';m=json.loads(inventory.read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
native=r/'.local/goldengate-circt-tests/goldengate-circt';binary=w/('compiler-'+sha(native))
if not binary.exists():shutil.copy2(native,binary)
assert sha(binary)==sha(native)
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
target=next(t for t in m['targets'] if t['name']=='chipyard.AES256ECBRocketConfig');key=matrix.input_identity(m,target);old=r/'.local/config-matrix/vitis-integrated-20261120/inputs'/key;receipt=json.loads((old/'result.json').read_text())
dest=out/'inputs'/key
if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(old,dest,copy_function=os.link)
for p,h in receipt['products'].items():assert sha(dest/p)==h
cmd=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(inventory),'--compiler',str(binary),'--output',str(out),'--target',target['name'],'--platform','vitis','--baseline','--jobs','1','--axis','memory=','--axis','memory=FCFS16GBQuadRank','--axis','memory=FRFCFS16GBQuadRankLLC4MB','--compile-timeout','7200']
proof={'command':cmd,'compiler_sha256':sha(binary),'seeded_source_receipt':str(old/'result.json'),'seeded_source_receipt_sha256':sha(old/'result.json'),'frontend_sha256':m['frontend_sha256'],'planned_cells':3,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'matrix-start.json').write_text(json.dumps(proof,indent=2)+'\n')
with (w/'matrix.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
proof.update(returncode=p.returncode,compiler_preserved=sha(binary)==proof['compiler_sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'matrix-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Native Vitis DDR/base matrix',p.returncode,flush=True);print((w/'matrix.log').read_text()[-4500:],flush=True)

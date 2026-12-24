from pathlib import Path
import datetime,hashlib,json,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-routing';reference=r/'.local/config-matrix/fpga-managed-control';old=json.loads((reference/'source-reference.json').read_text());assert old['returncode']==0;build=json.loads((w/'cmake-build.json').read_text());assert build['returncode']==0 and build['unchanged_during_build'] and build['protected_artifacts_preserved'];binary=r/'.local/goldengate-circt-tests/goldengate-circt';cmd=old['command'].copy();cmd[0]=str(binary);out=w/'main-regression';out.mkdir(exist_ok=True);cmd[cmd.index('--output-dir')+1]=str(out)
with (w/'main-regression.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'main-regression.log').read_text()[-3000:]
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
source=reference/'source-reference';original,error=matrix.complete_files(source,'u250');assert not error,error;current,error=matrix.complete_files(out,'u250');assert not error,error
identical=[];path_only=[]
for name,digest in original.items():
 assert name in current,name
 if current[name]==digest:identical.append(name);continue
 a=(source/name).read_text();b=(out/name).read_text();assert name.endswith(('.f','.json')),name
 assert a.replace(str(source),'<OUTPUT>')==b.replace(str(out),'<OUTPUT>'),name;path_only.append(name)
assert original.keys()==current.keys()
proof=dict(passed=True,scope='Complete instrumented Rocket U250+Print compiler replay after CMake integration. Newly compiled helper APIs are linked but compiler-main FPGA selection remains pending; this is a preservation gate, not a new-platform claim.',command=cmd,returncode=p.returncode,compiler_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),frozen_reference_compiler_sha256=old['compiler_sha256'],byte_identical_products=identical,path_only_products=path_only,reference_products=original,current_products=current,producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'main-regression-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('main regression',len(identical),'identical',len(path_only),'path-only',flush=True)

from pathlib import Path
import json,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert build['returncode']==0;paths={}
for k in ['source_sha256','binary_sha256']:
 for p,h in build[k].items():assert sha(p)==h,p;paths[p]=h
for p in json.loads((r/'.local/config-matrix/fpga-managed-driver/official-build.json').read_text())['object_sha256']:paths[p]=sha(p)
p=b/'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';paths[str(p)]=sha(p)
dest=w/'build-snapshot';dest.mkdir(exist_ok=False);rows=[]
for name,h in paths.items():
 p=Path(name);q=dest/'files'/p.relative_to(r);q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q);assert sha(q)==h;rows.append({'original':name,'snapshot':str(q),'sha256':h,'bytes':p.stat().st_size})
(dest/'manifest.json').write_text(json.dumps({'files':rows,'compiler_sha256':build['binary_sha256'][str(b/'goldengate-circt')],'frozen_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n');print('Frozen current instrumentation native epoch',len(rows),'files')

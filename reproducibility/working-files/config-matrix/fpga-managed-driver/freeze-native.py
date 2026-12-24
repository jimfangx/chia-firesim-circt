from pathlib import Path
import json,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());official=json.loads((w/'official-build.json').read_text());paths={}
for group in ['source_sha256','binary_sha256']:
 paths.update(build[group])
paths.update(official['object_sha256']);paths[str(b/'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o')]=sha(b/'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o')
dest=w/'build-snapshot';dest.mkdir(exist_ok=False);rows=[]
for name,h in paths.items():
 p=Path(name);assert sha(p)==h,p;relative=p.relative_to(r);q=dest/'files'/relative;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q);assert sha(q)==h
 rows.append({'original':name,'snapshot':str(q),'sha256':h,'bytes':p.stat().st_size})
(dest/'manifest.json').write_text(json.dumps({'files':rows,'compiler_sha256':build['binary_sha256'][str(b/'goldengate-circt')],'frozen_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
print('Frozen current integrated compiler source/object epoch:',len(rows),'files',flush=True)

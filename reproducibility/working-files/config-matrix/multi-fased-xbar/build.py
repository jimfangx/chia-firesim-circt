from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';cpp=root/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sources={str(p.relative_to(cpp)):sha(p) for p in cpp.rglob('*') if p.is_file() and p.suffix in ['.cpp','.h']}
cmd=[str(root/'.conda-env/bin/cmake'),'--build',str(root/'.local/goldengate-circt-tests'),'--target','goldengate-circt','goldengate-host-memory-crossbar-test','goldengate-fased-multi-host-test','goldengate-host-memory-crossbar-attachment-test','goldengate-fpga-top-shell-test','--','-j','2']
with (w/'build.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'build-status.json').write_text(json.dumps({'returncode':r.returncode,'command':cmd,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':sources},indent=2)+'\n');assert r.returncode==0
for n,h in sources.items():assert sha(cpp/n)==h,n
for name,kind in [('goldengate-circt','compiler'),('goldengate-host-memory-crossbar-test','native-test'),('goldengate-fased-multi-host-test','host-test')]:
 p=root/'.local/goldengate-circt-tests'/name;h=sha(p);out=w/f'{kind}-{h}';
 if not out.exists():shutil.copy2(p,out)
 assert sha(out)==h;(w/f'{kind}.json').write_text(json.dumps({'path':str(out),'sha256':h},indent=2)+'\n');print(kind,h,flush=True)

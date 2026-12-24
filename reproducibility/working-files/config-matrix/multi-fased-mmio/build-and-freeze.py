from pathlib import Path
import datetime,hashlib,json,subprocess,shutil
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-mmio';cpp=root/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sources={str(p.relative_to(cpp)):sha(p) for p in cpp.rglob('*') if p.suffix in ['.h','.cpp'] and p.is_file()}
targets=['goldengate-circt','goldengate-fased-multi-mmio-test']+['goldengate-fased-'+n+'-test' for n in ['request-limits','request-profile','latency-registers','functional-model-register','response-errors','statistics','histograms','mmio-bank','control-banks','multi-timing']]+['goldengate-simulation-master-control-test','goldengate-clock-bridge-control-test']
cmd=[str(root/'.conda-env/bin/cmake'),'--build',str(root/'.local/goldengate-circt-tests'),'--target']+targets+['--','-j','2']
with (w/'build.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
record={'returncode':r.returncode,'command':cmd,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':sources};(w/'build-status.json').write_text(json.dumps(record,indent=2)+'\n');assert r.returncode==0
for p,h in sources.items():assert sha(cpp/p)==h
for name,kind in [('goldengate-circt','compiler'),('goldengate-fased-multi-mmio-test','native-test')]:
 p=root/'.local/goldengate-circt-tests'/name;h=sha(p);frozen=w/f'{kind}-{h}'
 if not frozen.exists():shutil.copy2(p,frozen)
 assert sha(frozen)==h;(w/f'{kind}.json').write_text(json.dumps({'path':str(frozen),'sha256':h},indent=2)+'\n');print(kind,h,flush=True)

import hashlib,json,subprocess
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path('/scratch/jfx/fsim-circt');SRC=ROOT/'sims/firesim/sim/goldengate-circt';OUT=ROOT/'.local/config-matrix/dmi-bridge/component-v2';OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
sources=[p for p in SRC.rglob('*') if p.is_file() and p.suffix in ['.cpp','.h','.py','.txt']]
inputs={str(p):sha(p) for p in sources}
protected=[ROOT/'.classpath_cache/firechip.jar',ROOT/'.local/goldengate-circt-tests/goldengate-print-binding-test']
protected_hash={str(p):sha(p) for p in protected}
cmd=[str(ROOT/'.conda-env/bin/cmake'),'--build',str(ROOT/'.local/goldengate-circt-tests'),'--target','goldengate-dmi-bridge-test','--parallel','2']
record={'command':cmd,'source_sha256':inputs,'protected_sha256':protected_hash,'started_utc':datetime.now(timezone.utc).isoformat()};write(OUT/'build-start.json',record)
with (OUT/'build.log').open('w') as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
record.update(returncode=r.returncode,sources_unchanged=all(sha(p)==h for p,h in inputs.items()),protected_preserved=all(sha(p)==h for p,h in protected_hash.items()),completed_utc=datetime.now(timezone.utc).isoformat());write(OUT/'build.json',record)
assert record['sources_unchanged'] and record['protected_preserved']
print(json.dumps({k:record[k] for k in ['returncode','sources_unchanged','protected_preserved']}),flush=True)
assert r.returncode==0

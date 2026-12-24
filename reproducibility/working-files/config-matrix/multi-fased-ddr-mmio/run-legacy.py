from pathlib import Path
import json,subprocess,hashlib,datetime,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-ddr-mmio';cpp=root/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
old=json.loads((root/'.local/config-matrix/multi-fased-ddr/legacy-build-status.json').read_text());command=old['command'];sources={str(p.relative_to(cpp)):sha(p) for p in cpp.rglob('*') if p.is_file() and p.suffix in ['.cpp','.h']}
with (w/'legacy-build.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'legacy-build-status.json').write_text(json.dumps(dict(returncode=r.returncode,command=command,source_sha256=sources,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert r.returncode==0
assert all(sha(cpp/n)==h for n,h in sources.items())
# The source CTest owns the shared LastTest.log until its wrapper saves it.
while not (w/'source-rtl-ctest-status.json').exists():time.sleep(5)
command=json.loads((root/'.local/config-matrix/multi-fased-ddr/legacy-ctest-status.json').read_text())['command'];targets=old['command'][old['command'].index('--target')+1:old['command'].index('--')];hashes={n:sha(root/'.local/goldengate-circt-tests'/n) for n in targets}
with (w/'legacy-ctest.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'legacy-ctest-detail.log').write_bytes((root/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log').read_bytes());(w/'legacy-ctest-status.json').write_text(json.dumps(dict(returncode=r.returncode,command=command,tool_sha256=hashes,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print(r.returncode,flush=True);raise SystemExit(r.returncode)

from pathlib import Path
import subprocess,json,datetime,time,hashlib
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-ddr-mmio';fixtures=root/'sims/firesim/sim/goldengate-circt/test/Support/Inputs/MultiFASEDDDRHeader/provenance.json'
while not fixtures.exists() or not (w/'legacy-ctest-status.json').exists():time.sleep(5)
assert json.loads((w/'legacy-ctest-status.json').read_text())['returncode']==0
native=json.loads((w/'header-test.json').read_text());assert hashlib.sha256(Path(native['path']).read_bytes()).hexdigest()==native['sha256']
command=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(root/'.local/goldengate-circt-tests'),'-R','^goldengate-fased-multi-ddr-header$','--no-tests=error','--output-on-failure']
with (w/'header-fixture-ctest.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'header-fixture-ctest-detail.log').write_bytes((root/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log').read_bytes());(w/'header-fixture-ctest-status.json').write_text(json.dumps(dict(returncode=r.returncode,command=command,header_tool_sha256=native['sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print(r.returncode,flush=True);raise SystemExit(r.returncode)

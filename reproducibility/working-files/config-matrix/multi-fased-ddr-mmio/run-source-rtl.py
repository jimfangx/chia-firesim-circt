from pathlib import Path
import subprocess,json,datetime,hashlib
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-ddr-mmio'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
native=json.loads((w/'native-test.json').read_text());assert sha(native['path'])==native['sha256']
emitter=root/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test';assert sha(emitter)=='af2491054072b16d149acc9e3487d5ae52057a59882f488a42dd67b55600cb01'
command=['python3',str(root/'sims/firesim/sim/goldengate-circt/test/Transforms/MultiFASEDDDRMMIORTLTest.py'),'--native-test',native['path'],'--rtl-emitter',str(emitter),'--verilator',str(root/'.conda-env/bin/verilator'),'--reference-dir',str(w/'frozen-reference'),'--output-dir',str(w/'source-rtl')]
with (w/'source-rtl.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'source-rtl-status.json').write_text(json.dumps(dict(returncode=r.returncode,command=command,native_test_sha256=native['sha256'],rtl_emitter_sha256=sha(emitter),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
print(r.returncode,flush=True);raise SystemExit(r.returncode)

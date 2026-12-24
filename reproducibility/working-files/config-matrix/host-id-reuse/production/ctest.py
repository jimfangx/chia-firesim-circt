from pathlib import Path
import json,hashlib,subprocess,shutil
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;b=r/'.local/goldengate-circt-tests';h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();images=json.loads((w/'images.json').read_text());assert all(h(v['path'])==v['sha256'] and h(b/n)==v['sha256']for n,v in images.items())
cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'-R','^goldengate-(f2-compiler-config|host-memory-crossbar|host-memory-crossbar-attachment|fased-multi-host|fased-multi-crossbar-attachment)$','--no-tests=error','--output-on-failure']
with(w/'ctest.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(b/'Testing/Temporary/LastTest.log',w/'LastTest.log');proof={'command':cmd,'returncode':run.returncode,'images':images,'binaries_unchanged':all(h(b/n)==v['sha256']for n,v in images.items())};(w/'ctest.json').write_text(json.dumps(proof,indent=2)+'\n');print((w/'ctest.log').read_text(),flush=True);assert run.returncode==0 and proof['binaries_unchanged']

from pathlib import Path
import json,subprocess,hashlib,shutil
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;build=r/'.local/goldengate-circt-tests';im=json.loads((w/'fixture.json').read_text());h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();assert h(im['path'])==im['sha256'] and h(build/'goldengate-fased-frfcfs-multi-test')==im['sha256']
cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-fased-frfcfs-multi$','--no-tests=error','--output-on-failure']
with(w/'ctest.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(build/'Testing/Temporary/LastTest.log',w/'LastTest.log');(w/'ctest.json').write_text(json.dumps({'command':cmd,'returncode':run.returncode,'fixture':im},indent=2)+'\n');print((w/'ctest.log').read_text(),flush=True);assert run.returncode==0 and h(build/'goldengate-fased-frfcfs-multi-test')==im['sha256']

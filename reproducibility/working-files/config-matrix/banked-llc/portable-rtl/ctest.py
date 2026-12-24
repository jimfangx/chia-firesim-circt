from pathlib import Path
import json,hashlib,subprocess,shutil
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;b=r/'.local/goldengate-circt-tests';h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'build.json').read_text());assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved'];images={}
for p,digest in build['binary_sha256'].items():
 assert h(p)==digest;dest=w/(Path(p).name+'-'+digest);shutil.copy2(p,dest);images[p]={'path':str(dest),'sha256':digest}
(w/'images.json').write_text(json.dumps(images,indent=2)+'\n');cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'-R','^goldengate-banked-fased-ddr-(34|36)-rtl$','--no-tests=error','--output-on-failure']
with(w/'ctest.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(b/'Testing/Temporary/LastTest.log',w/'LastTest.log');proof={'command':cmd,'returncode':run.returncode,'images':images,'binaries_unchanged':all(h(p)==v['sha256']for p,v in images.items())}
if run.returncode==0:
 proofs=[]
 for size in [34,36]:
  p=b/f'banked-fased-ddr-{size}-rtl/verification.json';copy=w/f'rtl-{size}-verification.json';shutil.copy2(p,copy);proofs.append({'path':str(p),'sha256':h(p),'copy':str(copy)})
 proof['rtl_proofs']=proofs
(w/'ctest.json').write_text(json.dumps(proof,indent=2)+'\n');print((w/'ctest.log').read_text(),flush=True);assert run.returncode==0 and proof['binaries_unchanged']

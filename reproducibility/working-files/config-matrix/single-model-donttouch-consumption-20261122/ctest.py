from pathlib import Path
import subprocess,json,hashlib,resource,shutil,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests';src=root/'sims/firesim/sim/goldengate-circt';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
resource.setrlimit(resource.RLIMIT_CORE,(0,0));soft,hard=resource.getrlimit(resource.RLIMIT_STACK);resource.setrlimit(resource.RLIMIT_STACK,(8*1024*1024,hard))
pins=json.loads((out/'source-after.json').read_text());assert all(D(src/f)==h for f,h in pins.items());br=json.loads((out/'build-result.json').read_text());assert br['returncode']==0 and br['inputs_unchanged'] and br['protected_preserved']
cmd=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'--output-on-failure','--no-tests=error','-j','1','-R','^goldengate-(single-model-donttouch|fame-annotations|simulator-rtl-(absolute|relative|filename)|fased-read-translation|retained-donttouch-rtl)$']
start=time.monotonic()
with (out/'ctest.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
last=build/'Testing/Temporary/LastTest.log';shutil.copy2(last,out/'ctest-LastTest.log');record={'command':cmd,'returncode':r.returncode,'seconds':round(time.monotonic()-start,3),'source_sha256':pins,'inputs_unchanged':all(D(src/f)==h for f,h in pins.items()),'log_sha256':D(out/'ctest.log'),'LastTest_sha256':D(out/'ctest-LastTest.log'),'binaries':{n:D(build/n) for n in ['goldengate-simulator-rtl-test','goldengate-fased-read-translation-test','goldengate-fame-annotations-test','goldengate-circt']}}
(out/'ctest-result.json').write_text(json.dumps(record,indent=2)+'\n');print('Native memory-origin and simulator regressions finished',r.returncode,flush=True);assert r.returncode==0 and record['inputs_unchanged']

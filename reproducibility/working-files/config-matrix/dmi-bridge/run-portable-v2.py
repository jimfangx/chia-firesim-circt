from pathlib import Path
import hashlib,json,subprocess,shutil
ROOT=Path('/scratch/jfx/fsim-circt');SRC=ROOT/'sims/firesim/sim/goldengate-circt';BUILD=ROOT/'.local/goldengate-circt-tests';OUT=ROOT/'.local/config-matrix/dmi-bridge/portable-v2';OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
sources={str(p):sha(p) for p in SRC.rglob('*') if p.is_file() and p.suffix in ['.cpp','.h','.py','.txt']}
protected={str(p):sha(p) for p in [ROOT/'.classpath_cache/firechip.jar',BUILD/'goldengate-print-binding-test',BUILD/'goldengate-dmi-bridge-test']}
commands=[[str(ROOT/'.conda-env/bin/cmake'),'-S',str(SRC),'-B',str(BUILD)], [str(ROOT/'.conda-env/bin/ctest'),'--test-dir',str(BUILD),'--no-tests=error','-R','^goldengate-dmi-bridge(-source-rtl)?$','--output-on-failure','-j','1']]
results=[]
for i,cmd in enumerate(commands):
 with (OUT/('portable-configure.log' if i==0 else 'portable-ctest.log')).open('w') as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
 results.append({'command':cmd,'returncode':r.returncode})
 if r.returncode:break
shutil.copyfile(BUILD/'Testing/Temporary/LastTest.log',OUT/'portable-LastTest.log')
record={'commands':results,'passed':all(x['returncode']==0 for x in results) and len(results)==2,'source_sha256':sources,'sources_unchanged':all(sha(p)==h for p,h in sources.items()),'protected_sha256':protected,'protected_preserved':all(sha(p)==h for p,h in protected.items())};write(OUT/'portable-ctest.json',record);print({k:v for k,v in record.items() if isinstance(v,bool)},flush=True);assert record['passed'] and record['sources_unchanged'] and record['protected_preserved']

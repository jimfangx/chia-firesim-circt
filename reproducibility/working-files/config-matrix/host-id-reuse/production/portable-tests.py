from pathlib import Path
import json,subprocess,sys,shutil
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
build=r/'.local/goldengate-circt-tests';source=r/'sims/firesim/sim/goldengate-circt';images=json.loads((w/'images.json').read_text());protected={str(p):matrix.digest(p) for p in [build/'goldengate-circt',build/'goldengate-host-memory-crossbar-test',build/'goldengate-print-binding-test',r/'.classpath_cache/firechip.jar']};assert matrix.digest(build/'goldengate-host-memory-crossbar-test')==images['goldengate-host-memory-crossbar-test']['sha256'];sources={str(p):matrix.digest(p) for p in source.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.cmake'] or p.name=='CMakeLists.txt')};commands=[]
cmd=[str(r/'.conda-env/bin/cmake'),'-S',str(source),'-B',str(build)];commands.append(cmd)
with(w/'portable-configure.log').open('w') as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert run.returncode==0,(w/'portable-configure.log').read_text()[-4000:];assert all(matrix.digest(p)==v for p,v in protected.items())
cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-host-id-reuse-.*-rtl$','--no-tests=error','--output-on-failure','-j','1'];commands.append(cmd)
with(w/'portable-ctest.log').open('w') as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copyfile(build/'Testing/Temporary/LastTest.log',w/'portable-LastTest.log');record={'commands':commands,'returncode':run.returncode,'protected_sha256':protected,'protected_unchanged':all(matrix.digest(p)==v for p,v in protected.items()),'source_sha256':sources,'sources_unchanged':all(matrix.digest(p)==v for p,v in sources.items())};matrix.write_json(w/'portable-ctest.json',record);print('Portable ID-reuse CTests',run.returncode,flush=True);assert run.returncode==0 and record['protected_unchanged'] and record['sources_unchanged']

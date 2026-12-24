from pathlib import Path
import json,subprocess,hashlib,shutil,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();rows=json.loads((w/'ctest-status.json').read_text())['results']
names=['vitis-shim','f1-shim','fpga-top-shell','metasim-interface-header']
for name in names:
 if name in rows and rows[name]['returncode']==0 and rows[name]['binary_preserved']:continue
 binary=b/('goldengate-'+name+'-test')
 if not binary.exists():raise RuntimeError('missing required test binary '+str(binary))
 digest=sha(binary);cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'--no-tests=error','-R','^goldengate-'+name+'$','--output-on-failure']
 with (w/(name+'-ctest.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 shutil.copy2(b/'Testing/Temporary/LastTest.log',w/(name+'-LastTest.log'));rows[name]={'command':cmd,'returncode':p.returncode,'binary_sha256':digest,'binary_preserved':sha(binary)==digest,'log_sha256':sha(w/(name+'-ctest.log')),'last_test_sha256':sha(w/(name+'-LastTest.log'))}
 (w/'ctest-status.json').write_text(json.dumps({'passed':all(x['returncode']==0 and x['binary_preserved'] for x in rows.values()),'completed':len(rows),'expected':len(names),'results':rows,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n');print('CTest',name,p.returncode,flush=True)
 if p.returncode:print((w/(name+'-ctest.log')).read_text(),flush=True)
 assert not p.returncode and rows[name]['binary_preserved']

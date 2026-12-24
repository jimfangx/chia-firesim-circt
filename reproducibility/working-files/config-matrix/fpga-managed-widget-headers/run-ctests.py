from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-widget-headers';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build'];results={}
for name in ['simulation-master-header','clock-bridge-header','reset-pulse-header','uart-header','peek-poke-header','blockdev-header','loadmem-header']:
 binary=b/('goldengate-'+name+'-test');digest=sha(binary);cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'--no-tests=error','-R','^goldengate-'+name+'$','--output-on-failure'];log=w/(name+'-ctest.log')
 with log.open('w') as out:p=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT)
 last=w/(name+'-LastTest.log');shutil.copy2(b/'Testing/Temporary/LastTest.log',last);result=dict(command=cmd,returncode=p.returncode,binary_sha256=digest,binary_preserved=sha(binary)==digest,log_sha256=sha(log),last_test_sha256=sha(last),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());results[name]=result;(w/'ctest-status.json').write_text(json.dumps(dict(passed=all(row['returncode']==0 and row['binary_preserved'] for row in results.values()),completed=len(results),expected=7,results=results),indent=2)+'\n');print(log.read_text(),flush=True);assert p.returncode==0 and result['binary_preserved']
print('Seven original bridge-header suites passed',flush=True)

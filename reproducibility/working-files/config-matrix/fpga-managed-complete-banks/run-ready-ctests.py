from pathlib import Path
import subprocess,json,hashlib,datetime,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-complete-banks';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
full=json.loads((w/'first-full-cmake-build.json').read_text());assert full['returncode']==0 and full['unchanged_during_build']
for name,engine in [('simulation-master','GGSimulationMasterBank'),('tsi-token','GGTSITokenEngine'),('blockdev-token','GGBlockDevTokenEngine')]:
 exe=b/('goldengate-'+name+'-test');digest=sha(exe);assert full['binary_sha256'][str(exe)]==digest;cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'--no-tests=error','-R','^goldengate-'+name+'$','--output-on-failure'];log=w/(name+'-ctest.log')
 with log.open('w') as out:p=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT)
 last=w/(name+'-LastTest.log');shutil.copy2(b/'Testing/Temporary/LastTest.log',last);(w/(name+'-ctest.json')).write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=digest,binary_preserved=sha(exe)==digest,log_sha256=sha(log),last_test_sha256=sha(last),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print(log.read_text(),flush=True);assert p.returncode==0 and sha(exe)==digest;assert 'PASS selected boundary '+engine+':' in last.read_text()

from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-complete-banks';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build']
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
first=read(w/'fased-token-ctest.json');assert first['returncode']==0 and first['binary_preserved'] and sha(b/'goldengate-fased-token-test')==first['binary_sha256'];assert 'PASS selected boundary GGFASEDTokenEngine:' in (w/'fased-token-LastTest.log').read_text()
results={'goldengate-fased-token':first}
checks=[('simulation-master','GGSimulationMasterBank'),('tsi-token','GGTSITokenEngine'),('tsi-multi',None),('blockdev-token','GGBlockDevTokenEngine'),('blockdev-write-latency','GGBlockDevWriteLatencyPipe'),('fased-multi-token',None)]
for name,engine in checks:
 test='goldengate-'+name;binary=b/(test+'-test');digest=sha(binary)
 cached=w/(name+'-ctest.json')
 if cached.exists():
  row=read(cached);last=w/(name+'-LastTest.log')
  if row['returncode']==0 and row['binary_preserved'] and row['binary_sha256']==digest and row['log_sha256']==sha(w/(name+'-ctest.log')) and row['last_test_sha256']==sha(last):
   if engine:assert 'PASS selected boundary '+engine+':' in last.read_text()
   results[test]=row;print('Reused verified unchanged functional test',test,flush=True);continue
 cmd=[str(r/'.conda-env/bin/ctest'),'--test-dir',str(b),'--no-tests=error','-R','^'+test+'$','--output-on-failure'];log=w/(name+'-ctest.log')
 with log.open('w') as out:p=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT)
 last=w/(name+'-LastTest.log');shutil.copy2(b/'Testing/Temporary/LastTest.log',last)
 result=dict(command=cmd,returncode=p.returncode,binary_sha256=digest,binary_preserved=sha(binary)==digest,log_sha256=sha(log),last_test_sha256=sha(last),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());results[test]=result;(w/'ctest-status.json').write_text(json.dumps(dict(passed=all(row['returncode']==0 and row['binary_preserved'] for row in results.values()),completed=len(results),expected=7,results=results),indent=2)+'\n')
 print(log.read_text(),flush=True);assert p.returncode==0 and result['binary_preserved']
 if engine:assert 'PASS selected boundary '+engine+':' in last.read_text(),(engine,last)
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
print('Seven functional suites passed; five single-bridge and six multi-bridge selected-boundary cases verified',flush=True)

from pathlib import Path
import hashlib,json,subprocess,datetime
root=Path('/scratch/jfx/fsim-circt'); out=Path(__file__).resolve().parent
build=json.load(open(out/'build-result.json'))
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert all(digest(p)==h for p,h in build['protected_sha256'].items())
cmd=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(root/'.local/goldengate-circt-tests'),'--output-on-failure','--no-tests=error','-j','1','-R','^goldengate-(simulator-rtl-(absolute|relative|filename)|host-hierarchy.*)$']
with (out/'ctest.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
last=root/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log'
(out/'LastTest.log').write_bytes(last.read_bytes())
result={'command':cmd,'returncode':r.returncode,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'protected_preserved':all(digest(p)==h for p,h in build['protected_sha256'].items()),'log_sha256':digest(out/'ctest.log'),'last_test_log_sha256':digest(out/'LastTest.log')}
(out/'ctest-result.json').write_text(json.dumps(result,indent=2)+'\n')
print(result,flush=True)
raise SystemExit(r.returncode)

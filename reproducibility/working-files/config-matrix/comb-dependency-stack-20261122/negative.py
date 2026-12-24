from pathlib import Path
import hashlib,json,resource,subprocess,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
src=root/'sims/firesim/sim/goldengate-circt'
files=[p for p in src.rglob('*') if p.is_file() and (p.suffix in ('.cpp','.h') or p.name=='CMakeLists.txt')]
hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
cmd=[str(root/'.conda-env/bin/cmake'),'--build',str(root/'.local/goldengate-circt-tests'),'--parallel','2','--target','goldengate-comb-dependency-test']
start=time.monotonic()
with (out/'negative-build.log').open('w') as log: build=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
result={'build_returncode':build.returncode,'command':cmd,'source_sha256':hashes}
assert hashes=={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'source changed during build'
if build.returncode==0:
 exe=root/'.local/goldengate-circt-tests/goldengate-comb-dependency-test'
 frozen=out/'old-comb-dependency-test'
 frozen.write_bytes(exe.read_bytes());frozen.chmod(0o555)
 soft,hard=resource.getrlimit(resource.RLIMIT_STACK);resource.setrlimit(resource.RLIMIT_STACK,(min(8*1024*1024,hard) if hard!=resource.RLIM_INFINITY else 8*1024*1024,hard))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 with (out/'negative.log').open('w') as log: run=subprocess.run([str(frozen),'--deep-only'],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 result.update(returncode=run.returncode,executable_sha256=hashlib.sha256(frozen.read_bytes()).hexdigest(),stack_limit_bytes=resource.getrlimit(resource.RLIMIT_STACK)[0])
result['seconds']=round(time.monotonic()-start,3)
(out/'negative-result.json').write_text(json.dumps(result,indent=2)+'\n')
print({k:v for k,v in result.items() if k!='source_sha256'},flush=True)

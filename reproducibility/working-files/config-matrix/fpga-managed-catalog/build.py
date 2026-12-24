from pathlib import Path
import datetime,hashlib,json,os,subprocess,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-catalog';src=r/'sims/firesim/sim/goldengate-circt';env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':/opt/Xilinx/2025.2/Vitis/bin:'+env.get('PATH','')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=[p for p in src.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h'] or p.name=='CMakeLists.txt')];before={str(p):sha(p) for p in paths}
cmd=[r/'.conda-env/bin/cmake','--build',r/'.local/goldengate-circt-tests','--target','goldengate-print-binding-test','goldengate-print-host-test','--','-j','2'];cmd=list(map(str,cmd))
with (w/'build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
after={str(p):sha(p) for p in paths};(w/'build-status.json').write_text(json.dumps(dict(returncode=p.returncode,command=cmd,source_sha256=after,unchanged_during_build=before==after,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('build',p.returncode,'source unchanged',before==after,flush=True)
assert p.returncode==0
cmd=[r/'.conda-env/bin/ctest','--test-dir',r/'.local/goldengate-circt-tests','--no-tests=error','--output-on-failure','-R','^goldengate-(print-(host|binding|f2-control|nested-cpu-allocation)|fpga-bridge-catalog)$'];cmd=list(map(str,cmd))
with (w/'ctest.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
shutil.copy2(r/'.local/goldengate-circt-tests/Testing/Temporary/LastTest.log',w/'ctest-detail.log');(w/'ctest-status.json').write_text(json.dumps(dict(returncode=p.returncode,command=cmd,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print((w/'ctest.log').read_text(),flush=True);assert p.returncode==0

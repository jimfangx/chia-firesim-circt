from pathlib import Path
import json,subprocess,hashlib,concurrent.futures
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-complete-banks';commands=json.loads((w/'compile-commands.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();before={cmd[-1]:sha(cmd[-1]) for cmd in commands}
def build(cmd):
 name=Path(cmd[-1]).stem
 with (w/(name+'-compile.log')).open('w') as log:p=subprocess.run(cmd,cwd=r/'.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
 print(name,p.returncode,flush=True);return p.returncode
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(build,commands))
assert all(result==0 for result in results),results;assert all(sha(name)==digest for name,digest in before.items())
(w/'implementation-build.json').write_text(json.dumps(dict(commands=commands,returncodes=results,source_sha256=before,object_sha256={str(w/(Path(cmd[-1]).stem+'.o')):sha(w/(Path(cmd[-1]).stem+'.o')) for cmd in commands}),indent=2)+'\n')

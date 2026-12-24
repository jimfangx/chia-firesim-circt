from pathlib import Path
import json,subprocess,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-header';b=r/'.local/goldengate-circt-tests';cmd=json.loads((w/'cmake-emit-link-command.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (w/'cmake-emit-link.log').open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'cmake-emit-link.log').read_text()[-2500:];rows=[]
for label,source,expected in [('trace-first',r/'.local/config-matrix/fpga-managed-trace-routing/production.mlir',w/'trace-driver.const.h'),('print-first',w/'print-first/production.mlir',w/'print-first/trace-driver.const.h')]:
 out=w/('cmake-'+label+'.const.h');command=[str(w/'cmake-emit-header'),str(source),str(out)]
 with (w/('cmake-'+label+'.log')).open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(w/('cmake-'+label+'.log')).read_text()[-2000:];assert out.read_bytes()==expected.read_bytes(),label;rows.append(dict(label=label,command=command,input_sha256=sha(source),byte_identical_header_sha256=sha(out)))
objects=[]
for token in cmd:
 if token.endswith('.o'):
  path=Path(token);path=path if path.is_absolute() else b/path;objects.append(dict(path=str(path),sha256=sha(path)))
(w/'cmake-api-verification.json').write_text(json.dumps(dict(passed=True,scope='Actual CMake Main implementation objects execute the allocated TracerV API on both retained actual production source orders and emit byte-identical headers to the standalone verifier.',link_command=cmd,binary_sha256=sha(w/'cmake-emit-header'),cases=rows,linked_objects=objects,producer_sha256=sha(Path(__file__)),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('Official CMake API replay passes both real source orders',flush=True)

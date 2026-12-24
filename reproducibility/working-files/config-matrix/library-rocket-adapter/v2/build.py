from pathlib import Path
import json,subprocess,sys,datetime
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix;from frontend_overlay import overlay
source=[r/'generators/rocket-chip/src/main/scala/system/Configs.scala',r/'automation/config_matrix/reference/LibraryRocketHarness.scala',r/'automation/config_matrix/reference/LibraryConfigParameters.scala'];old=json.loads((w/'attempt0/compile-command.json').read_text());cmd=old['command'][:old['command'].index('-d')];classes=w/'validated-classes';classes.mkdir();cmd+=['-d',str(classes)]+list(map(str,source));inputs={str(p):matrix.digest(p) for p in source};inputs[cmd[0]]=matrix.digest(cmd[0])
for flag in ['-cp','-classpath']:
 for p in cmd[cmd.index(flag)+1].split(':'):inputs[p]=matrix.digest(p)
for flag in cmd:
 if flag.startswith('-Xplugin:'):p=flag.split(':',1)[1];inputs[p]=matrix.digest(p)
protected={str(p):matrix.digest(p)for p in [r/'.classpath_cache/firechip.jar',r/'.local/goldengate-circt-tests/goldengate-print-binding-test']};record={'command':cmd,'input_sha256':inputs,'protected_sha256':protected,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};matrix.write_json(w/'compile-start.json',record)
with(w/'compile.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
record.update(returncode=run.returncode,inputs_unchanged=all(matrix.digest(p)==v for p,v in inputs.items()),protected_preserved=all(matrix.digest(p)==v for p,v in protected.items()));matrix.write_json(w/'compile-result.json',record);print('Library adapter isolated Scala compile',run.returncode,flush=True)
if run.returncode:print((w/'compile.log').read_text()[-4000:],flush=True)
assert run.returncode==0 and record['inputs_unchanged'] and record['protected_preserved'];overlay(Path(cmd[cmd.index('-classpath')+1]),classes,w/'frontend.jar',w/'frontend-build.json')
cmd=[cmd[0],'-Xmx2G','-cp',str(w/'frontend.jar'),'configmatrix.LibraryConfigParameters',str(w/'candidate-configs.txt')];before=matrix.digest(w/'frontend.jar')
with(w/'parameters.jsonl').open('w')as out, (w/'parameters.log').open('w')as err:run=subprocess.run(cmd,stdout=out,stderr=err)
assert run.returncode==0;rows=[json.loads(line)for line in(w/'parameters.jsonl').read_text().splitlines()if line.startswith('{')];assert len(rows)==27;assert matrix.digest(w/'frontend.jar')==before;matrix.write_json(w/'parameters-verification.json',{'command':cmd,'returncode':run.returncode,'frontend_sha256':before,'results':rows});print('Original architectural Parameters verified',sum(c['status']=='parameters_verified'for c in rows),'/',len(rows),flush=True)
for row in rows:
 if row['status']!='parameters_verified':print(row,flush=True)

from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();old=read(r/'.local/config-matrix/fpga-managed-memory/production-official-build.json')['commands'];runs={};inputs=read(r/'.local/config-matrix/fpga-managed-complete-banks/run.json')['command'][1:-1]
for mode,source,arguments in [('vitis-banks','vitis-banks-probe.cpp',inputs+[str(w/'vitis-banks')]),('vitis-memory','vitis-memory-probe.cpp',[str(w/'vitis-banks.mlir'),str(w/'vitis-memory')])]:
 cmds=[[a.replace(str(r/'.local/config-matrix/fpga-managed-memory/memory-probe.cpp'),str(w/source)).replace(str(r/'.local/config-matrix/fpga-managed-memory/production.o'),str(w/(mode+'.o'))).replace(str(r/'.local/config-matrix/fpga-managed-memory/memory-probe-official'),str(w/(mode+'-probe'))) for a in cmd] for cmd in old]
 for i,a in enumerate(cmds[1]):
  if a=='CMakeFiles/goldengate-circt.dir/lib/Support/FPGAManagedWidgetHeaders.cpp.o':cmds[1][i]=str(w/'FPGAManagedWidgetHeaders.o')
 for stage,cmd in zip(['compile','link'],cmds):
  with (w/(mode+'-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
  print(mode,stage,p.returncode,flush=True)
  if p.returncode:print((w/(mode+'-'+stage+'.log')).read_text()[-4500:],flush=True)
  assert p.returncode==0
 binary=sha(w/(mode+'-probe'));cmd=[str(w/(mode+'-probe'))]+arguments;input_hash={str(p):sha(p) for p in map(Path,arguments) if p.is_file()};(w/(mode+'-start.json')).write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=input_hash,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
 with (w/(mode+'-run.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(mode,'run',p.returncode,flush=True);print((w/(mode+'-run.log')).read_text()[-3000:],flush=True)
 runs[mode]=dict(commands=cmds,command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/(mode+'-probe'))==binary,input_sha256=input_hash,source_sha256={str(w/source):sha(w/source)},object_sha256={str(Path(a) if Path(a).is_absolute() else b/a):sha(Path(a) if Path(a).is_absolute() else b/a) for a in cmds[1] if a.endswith('.o')},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'vitis-geometry-runs.json').write_text(json.dumps(runs,indent=2)+'\n');assert p.returncode==0

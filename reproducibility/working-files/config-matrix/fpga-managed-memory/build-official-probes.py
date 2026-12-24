from pathlib import Path
import datetime,hashlib,json,shlex,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build']
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
old=read(r/'.local/config-matrix/fpga-managed-complete-banks/commands.json')[0]
query=['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'];text=subprocess.check_output(query,cwd=b,text=True);lines=[line for line in text.splitlines() if ' -o goldengate-circt ' in line and 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' in line];assert len(lines)==1,lines
tokens=shlex.split(lines[0]);start=tokens.index('/usr/bin/c++');template=tokens[start:];template=template[:template.index('&&')] if '&&' in template else template
entry='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';assert entry in template
for mode,source,executable,args in [
 ('production','memory-probe.cpp','memory-probe-official',[r/'.local/config-matrix/fpga-managed-complete-banks/production.mlir',w/'production-official']),
 ('headers','header-probe.cpp','header-probe',[w/'production-official.mlir',w/'legacy-reference/post-fame-fpga-top.mlir',r/'.local/config-matrix/fpga-managed-seven-banks/production.mlir',w/'drivers',r/'.local/config-matrix/fpga-managed-complete-banks/production.regions.tsv',r/'.local/config-matrix/fpga-managed-complete-banks/production.mlir'])]:
 compile=[a.replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/probe.o'),str(w/(mode+'.o'))).replace(str(r/'.local/config-matrix/fpga-managed-complete-banks/production-probe.cpp'),str(w/source)) for a in old]
 link=template.copy();link[link.index(entry)]=str(w/(mode+'.o'));out=link.index('-o')+1;assert link[out]=='goldengate-circt';link[out]=str(w/executable);link=[a for a in link if not a.startswith('-Wl,--dependency-file=')]
 source_hash=sha(w/source)
 for stage,cmd in zip(['compile','link'],[compile,link]):
  log=w/(mode+'-official-'+stage+'.log')
  with log.open('w') as out:p=subprocess.run(cmd,cwd=b,stdout=out,stderr=subprocess.STDOUT)
  print(mode,stage,p.returncode,flush=True)
  if p.returncode:print(log.read_text()[-4500:],flush=True)
  assert p.returncode==0
 binary=sha(w/executable);objects={str(Path(a) if Path(a).is_absolute() else b/a):sha(Path(a) if Path(a).is_absolute() else b/a) for a in link if a.endswith('.o')}
 (w/(mode+'-official-build.json')).write_text(json.dumps(dict(commands=[compile,link],binary_sha256=binary,source_sha256={str(w/source):source_hash},object_sha256=objects),indent=2)+'\n')
 cmd=[str(w/executable)]+list(map(str,args));inputs={str(p):sha(p) for p in args if p.is_file()};start=dict(command=cmd,binary_sha256=binary,input_sha256=inputs,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/(mode+'-official-run-start.json')).write_text(json.dumps(start,indent=2)+'\n')
 log=w/(mode+'-official-run.log')
 with log.open('w') as out:p=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT)
 print(log.read_text()[-6500:],flush=True)
 (w/(mode+'-official-run.json')).write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/executable)==binary,input_sha256=inputs,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
 assert p.returncode==0;assert sha(w/source)==source_hash

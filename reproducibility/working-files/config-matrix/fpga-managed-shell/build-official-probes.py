from pathlib import Path
import datetime,hashlib,json,shlex,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
old=read(r/'.local/config-matrix/fpga-managed-memory/production-official-build.json')['commands'][0];text=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=b,text=True);lines=[x for x in text.splitlines() if ' -o goldengate-circt ' in x and 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' in x];assert len(lines)==1;tokens=shlex.split(lines[0]);template=tokens[tokens.index('/usr/bin/c++'):];template=template[:template.index('&&')] if '&&' in template else template;entry='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';runs={}
inputs=read(r/'.local/config-matrix/fpga-managed-complete-banks/run.json')['command'][1:-1]
cases=[('shell','shell-probe.cpp',[str(r/'.local/config-matrix/fpga-managed-memory/production-official.mlir'),str(w/'official-shell')]),('vitis-banks','vitis-banks-probe.cpp',inputs+[str(w/'official-vitis-banks')]),('vitis-memory','vitis-memory-probe.cpp',[str(w/'official-vitis-banks.mlir'),str(w/'official-vitis-memory')]),('vitis-shell','shell-probe.cpp',[str(w/'official-vitis-memory.mlir'),str(w/'official-vitis-shell')]),('vitis-streams','check-stream-headers.cpp',[str(w/'official-vitis-memory.mlir'),str(w/'official-vitis-streams')])]
for mode,source,args in cases:
 compile=[a.replace(str(r/'.local/config-matrix/fpga-managed-memory/memory-probe.cpp'),str(w/source)).replace(str(r/'.local/config-matrix/fpga-managed-memory/production.o'),str(w/(mode+'-official.o'))) for a in old];link=template.copy();link[link.index(entry)]=str(w/(mode+'-official.o'));out=link.index('-o')+1;assert link[out]=='goldengate-circt';link[out]=str(w/(mode+'-official-probe'));link=[a for a in link if not a.startswith('-Wl,--dependency-file=')]
 for stage,cmd in zip(['compile','link'],[compile,link]):
  with (w/(mode+'-official-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
  print(mode,stage,p.returncode,flush=True)
  if p.returncode:print((w/(mode+'-official-'+stage+'.log')).read_text()[-4500:],flush=True)
  assert p.returncode==0
 binary=sha(w/(mode+'-official-probe'));cmd=[str(w/(mode+'-official-probe'))]+args;input_hash={str(p):sha(p) for p in map(Path,args) if p.is_file()};(w/(mode+'-official-start.json')).write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=input_hash,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
 with (w/(mode+'-official-run.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(mode,'run',p.returncode,flush=True);print((w/(mode+'-official-run.log')).read_text()[-4000:],flush=True)
 runs[mode]=dict(commands=[compile,link],command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/(mode+'-official-probe'))==binary,input_sha256=input_hash,source_sha256={str(w/source):sha(w/source)},object_sha256={str(Path(a) if Path(a).is_absolute() else b/a):sha(Path(a) if Path(a).is_absolute() else b/a) for a in link if a.endswith('.o')},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'official-runs.json').write_text(json.dumps(runs,indent=2)+'\n');assert p.returncode==0
 for q,h in build['source_sha256'].items():assert sha(q)==h,q

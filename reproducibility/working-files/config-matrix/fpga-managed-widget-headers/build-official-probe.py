from pathlib import Path
import datetime,hashlib,json,shlex,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-widget-headers';b=r/'.local/goldengate-circt-tests';read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=read(w/'cmake-build.json');assert build['returncode']==0 and build['unchanged_during_build']
for name,digest in build['source_sha256'].items():assert sha(name)==digest,name
old=read(r/'.local/config-matrix/fpga-managed-complete-banks/commands.json');compile=[a.replace('/fpga-managed-complete-banks/','/fpga-managed-widget-headers/').replace('production-probe.cpp','header-probe.cpp') for a in old[0]]
query=['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'];text=subprocess.check_output(query,cwd=b,text=True);lines=[line for line in text.splitlines() if ' -o goldengate-circt ' in line and 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' in line];assert len(lines)==1,lines;tokens=shlex.split(lines[0]);start=tokens.index('/usr/bin/c++');link=tokens[start:];link=link[:link.index('&&')] if '&&' in link else link
entry='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';assert entry in link;link[link.index(entry)]=str(w/'probe.o');out=link.index('-o')+1;assert link[out]=='goldengate-circt';link[out]=str(w/'header-probe');link=[a for a in link if not a.startswith('-Wl,--dependency-file=')]
commands=[compile,link];(w/'commands-official.json').write_text(json.dumps(commands,indent=2)+'\n');source_hash=sha(w/'header-probe.cpp')
for stage,cmd in zip(['official-probe-compile','official-probe-link'],commands):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True)
 if p.returncode:print((w/(stage+'.log')).read_text()[-3000:],flush=True)
 assert p.returncode==0
binary=sha(w/'header-probe');objects={str(Path(a) if Path(a).is_absolute() else b/a):sha(Path(a) if Path(a).is_absolute() else b/a) for a in link if a.endswith('.o')};(w/'official-build.json').write_text(json.dumps(dict(commands=commands,binary_sha256=binary,source_sha256={str(w/'header-probe.cpp'):source_hash},object_sha256=objects),indent=2)+'\n')
cmd=[str(w/'header-probe'),str(r/'.local/config-matrix/fpga-managed-complete-banks/production.mlir'),str(r/'.local/config-matrix/fpga-managed-complete-banks/legacy-reference/post-fame-fased-control.mlir'),str(r/'.local/config-matrix/fpga-managed-seven-banks/production.mlir'),str(w/'drivers'),str(r/'.local/config-matrix/fpga-managed-complete-banks/production.regions.tsv')];inputs={str(Path(a)):sha(a) for a in [cmd[1],cmd[2],cmd[3],cmd[5]]};(w/'official-run-start.json').write_text(json.dumps(dict(command=cmd,binary_sha256=binary,input_sha256=inputs,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'official-run.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
print((w/'official-run.log').read_text()[-6000:],flush=True);(w/'official-run.json').write_text(json.dumps(dict(command=cmd,returncode=p.returncode,binary_sha256=binary,binary_preserved=sha(w/'header-probe')==binary,input_sha256=inputs,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert p.returncode==0;assert sha(w/'header-probe.cpp')==source_hash

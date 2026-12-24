from pathlib import Path
import json,subprocess,shlex,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';b=r/'.local/goldengate-circt-tests';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build']
for p,h in build['source_sha256'].items():assert sha(p)==h,p
manual=json.loads((w/'probe-build.json').read_text());compile=[x.replace(str(w/'probe.o'),str(w/'official-probe.o')) for x in manual['commands'][0]]
lines=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=b,text=True).splitlines();line=[s for s in lines if ' -o goldengate-circt ' in s and 'CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' in s];assert len(line)==1
tokens=shlex.split(line[0]);link=tokens[tokens.index('/usr/bin/c++'):];link=link[:link.index('&&')] if '&&' in link else link
entry='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o';link[link.index(entry)]=str(w/'official-probe.o');link[link.index('-o')+1]=str(w/'official-probe');link=[x for x in link if not x.startswith('-Wl,--dependency-file=')]
for stage,cmd in zip(['compile','link'],[compile,link]):
 with (w/('official-'+stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print('official',stage,p.returncode,flush=True)
 if p.returncode:print((w/('official-'+stage+'.log')).read_text()[-5000:],flush=True)
 assert not p.returncode
digest=sha(w/'official-probe');proof={'commands':[compile,link],'binary_sha256':digest,'source_sha256':{str(w/'driver-probe.cpp'):sha(w/'driver-probe.cpp')},'object_sha256':{str(Path(x) if Path(x).is_absolute() else b/x):sha(Path(x) if Path(x).is_absolute() else b/x) for x in link if x.endswith('.o')}};(w/'official-build.json').write_text(json.dumps(proof,indent=2)+'\n');runs={}
for mode,input,bits in [('control25',r/'.local/config-matrix/fpga-managed-memory/production-official.mlir',25),('vitis',r/'.local/config-matrix/fpga-managed-shell/official-vitis-memory.mlir',12)]:
 cmd=[str(w/'official-probe'),str(input),str(w/('official-'+mode)),str(bits)];start={'command':cmd,'binary_sha256':digest,'input_sha256':sha(input),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/(mode+'-official-start.json')).write_text(json.dumps(start,indent=2)+'\n')
 with (w/(mode+'-official-run.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 runs[mode]={**start,'returncode':p.returncode,'binary_preserved':sha(cmd[0])==digest,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'official-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print(mode,'official run',p.returncode,flush=True)
 if p.returncode:print((w/(mode+'-official-run.log')).read_text()[-5000:],flush=True)
 assert not p.returncode and runs[mode]['binary_preserved']

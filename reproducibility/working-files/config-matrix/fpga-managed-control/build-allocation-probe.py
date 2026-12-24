from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';b=r/'.local/goldengate-circt-tests';old=json.loads((w/'native-build.json').read_text());compile=old['commands'][1]
cmd=[x.replace(str(w/'control-probe.cpp'),str(w/'allocation-probe.cpp')).replace(str(w/'probe.o'),str(w/'allocation-probe.o')) for x in compile]
link=[x.replace(str(w/'probe.o'),str(w/'allocation-probe.o')) if x!=str(w/'control-probe') else str(w/'allocation-probe') for x in old['commands'][-1]]
for label,args in [('allocation-compile',cmd),('allocation-link',link)]:
 with (w/(label+'.log')).open('w') as log:p=subprocess.run(args,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 print(label,p.returncode,flush=True);assert p.returncode==0
(w/'allocation-build.json').write_text(json.dumps(dict(commands=[cmd,link],binary_sha256=hashlib.sha256((w/'allocation-probe').read_bytes()).hexdigest()),indent=2)+'\n')

from pathlib import Path
import hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-router';b=r/'.local/goldengate-circt-tests';old=json.loads((w/'native-build.json').read_text());compile=[x.replace(str(w/'router-probe.cpp'),str(w/'router-negative-probe.cpp')).replace(str(w/'probe.o'),str(w/'negative.o')) for x in old['commands'][1]];link=[x.replace(str(w/'probe.o'),str(w/'negative.o')) if x!=str(w/'router-probe') else str(w/'negative-probe') for x in old['commands'][-1]]
for stage,cmd in [('negative-compile',compile),('negative-link',link)]:
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(stage,p.returncode)
p=subprocess.run([str(w/'negative-probe')],capture_output=True,text=True);(w/'negative-run.log').write_text(p.stdout+p.stderr);assert p.returncode==0,p.stderr;proof=json.loads(p.stdout);assert proof['atomic_negatives']==16
proof.update(commands=[compile,link],binary_sha256=hashlib.sha256((w/'negative-probe').read_bytes()).hexdigest(),source_sha256=hashlib.sha256((w/'router-negative-probe.cpp').read_bytes()).hexdigest());(w/'negative-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('negative checks',proof['atomic_negatives'],flush=True)

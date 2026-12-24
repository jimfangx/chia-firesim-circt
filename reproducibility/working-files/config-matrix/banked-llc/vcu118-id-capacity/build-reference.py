from pathlib import Path
import hashlib,json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();old=json.loads((r/'.local/config-matrix/multi-fased-xbar/reference-scalac.json').read_text());cmd=old['command'];sources=[Path(p)for p in cmd[cmd.index('-d')+2:-1]]+[r/'automation/config_matrix/reference/HostMemoryIDCapacityReference.scala'];classes=w/'classes';classes.mkdir(exist_ok=True);command=cmd[:cmd.index('-d')]+['-d',str(classes)]+list(map(str,sources));inputs={str(p):h(p)for p in sources};inputs.update({str(Path(p)):h(p)for p in command[command.index('-classpath')+1].split(':')})
with(w/'build.log').open('w')as log:run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
(w/'build.json').write_text(json.dumps({'command':command,'returncode':run.returncode,'input_sha256':inputs},indent=2)+'\n');print('Original host ID-capacity reference build',run.returncode,flush=True)
if run.returncode:print((w/'build.log').read_text()[-3500:]);sys.exit(run.returncode)
cp=str(classes)+':'+command[command.index('-classpath')+1];runs=[]
for count in [1,2,4]:
 c=[command[0],'-Xmx2G','-cp',cp,'GenerateHostMemoryIDCapacityReference',str(w/f'count{count}'),str(count)]
 with(w/f'count{count}.log').open('w')as log:run=subprocess.run(c,stdout=log,stderr=subprocess.STDOUT)
 text=(w/f'count{count}.log').read_text();expected=0 if count<4 else 1;assert run.returncode==expected,(count,run.returncode,text[-2500:]);assert 'available=6 reuse=None'in text
 if count==4:assert 'required=7'in text and 'Required memory channel ID bits exceeds'in text
 runs.append({'count':count,'command':c,'returncode':run.returncode,'expected':expected,'log_sha256':h(w/f'count{count}.log')});(w/'verification.json').write_text(json.dumps({'passed':True,'cases':runs,'complete':len(runs)==3,'scope':'Original AXI4Xbar/default buffer chain and copied unchanged pinned FPGATop ID guard under real BaseXilinxVCU118Config. Does not establish host-ID-reuse support.'},indent=2)+'\n');print('Original VCU118 default host ID capacity',count,run.returncode,flush=True)
assert all(h(p)==v for p,v in inputs.items())

from pathlib import Path
import datetime,json,hashlib,subprocess
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';start=json.loads((w/'reference-compile-start.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (w/'reference-compile.log').open('w') as log:p=subprocess.run(start['command'],stdout=log,stderr=subprocess.STDOUT)
print('reference compile',p.returncode,flush=True)
if p.returncode:print((w/'reference-compile.log').read_text()[-6000:],flush=True)
assert p.returncode==0;rows={}
for memory,stream in [(False,False),(False,True),(True,False),(True,True)]:
 label='memory'+str(int(memory))+'-stream'+str(int(stream));out=w/label;out.mkdir(exist_ok=True);cmd=[start['command'][0],'-Xmx4G','-cp',start['runtime_classpath'],'midas.core.GenerateVitisShimReference',str(out),str(memory).lower(),str(stream).lower()]
 with (w/(label+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(label,p.returncode,flush=True)
 if p.returncode:print((w/(label+'.log')).read_text()[-6500:],flush=True)
 rows[label]=dict(command=cmd,returncode=p.returncode,products={str(p):sha(p) for p in out.rglob('*') if p.is_file()},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'reference-runs.json').write_text(json.dumps(rows,indent=2)+'\n');assert p.returncode==0
for p,h in start['source_sha256'].items():assert sha(p)==h,p
(w/'reference-build.json').write_text(json.dumps(dict(passed=True,compile=start,runs=rows,class_sha256={str(p):sha(p) for p in (w/'reference-classes').rglob('*.class')},scope='Unmodified VitisShim and helpers with exact pinned upstream FPGATop and current VitisConfig. Minimal test bridge bodies and a clock-only TargetBox are outside the physical-shim oracle scope.',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

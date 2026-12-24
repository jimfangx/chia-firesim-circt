from pathlib import Path
import json,subprocess,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-header';commands=json.loads((w/'bank-commands.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for stage,cmd in zip(['banks-compile','old-banks-link','new-banks-link'],commands):
 with (w/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=r/'.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
 print(stage,p.returncode,flush=True);assert p.returncode==0
for kind in ['old','new']:
 out=w/(kind+'-banks-output');out.mkdir(exist_ok=True);cmd=[str(w/(kind+'-banks')),str(out)];commands.append(cmd)
 with (w/(kind+'-banks.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(w/(kind+'-banks.log')).read_text()[-2000:]
 print(kind,(w/(kind+'-banks.log')).read_text().strip(),flush=True)
rows=[]
for p in sorted((w/'old-banks-output').glob('*.mlir')):
 current=w/'new-banks-output'/p.name;assert p.read_bytes()==current.read_bytes(),p.name;rows.append(dict(name=p.name,sha256=sha(p)))
assert len(rows)==24
(w/'bank-preservation-verification.json').write_text(json.dumps(dict(passed=True,scope='Previous frozen native trigger-bank builder versus reusable builder through complete native token/trigger construction. Byte-identical bank IR for 24 constructors: PC32/40/63, retire1/2/4/8, insn16/32, absent/present wdata. This is a refactoring preservation check against the prior compiled implementation; independent Scala behavior evidence remains in prior checkpoints.',cases=rows,commands=commands,old_trigger_sha256=sha(w/'before/trigger.o'),new_trigger_sha256=sha(w/'trigger.o'),source_sha256=sha(w/'generate-banks.cpp'),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('All 24 trigger-bank definitions byte-identical',flush=True)

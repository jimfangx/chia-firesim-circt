from pathlib import Path
import datetime,hashlib,json,re,subprocess
root=Path.cwd();work=root/'.local/config-matrix/fpga-managed-streams';old=json.loads((root/'.local/config-matrix/platform-scala-integration/verification.json').read_text());previous=old['command'];classes=work/'geometry-classes';classes.mkdir(exist_ok=True)
sources=[root/'sims/firesim/sim/midas/src/main/scala/midas/Config.scala',root/'sims/firesim/sim/midas/src/main/scala/configs/CompilerConfigs.scala',root/'sims/firesim/sim/midas/src/main/scala/configs/FASEDTargetConfigs.scala',work/'CheckVitis.scala'];command=previous[:previous.index('-d')+1]+[str(classes)]+list(map(str,sources))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (work/'geometry-scalac.log').open('w') as log:r=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0,(work/'geometry-scalac.log').read_text()[-4000:]
cmd=[command[0],'-Xmx1G','-cp',str(classes)+':'+command[command.index('-classpath')+1],'CheckVitis'];r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
assert r.returncode==0,r.stderr
geometry=json.loads(next(line for line in r.stdout.splitlines() if line.startswith('{')));shim=root/'sims/firesim/sim/midas/src/main/scala/midas/platform/VitisShim.scala';text=shim.read_text();offsets=re.findall(r'host_mem_cdc\.io\.s_axi\.(?:araddr|awaddr)\s*:=\s*(0x[0-9a-fA-F]+)L\.U',text);assert len(offsets)==2 and len(set(offsets))==1
geometry['physical_memory_offset']=int(offsets[0],16)
record=dict(passed=True,commands=[command,cmd],geometry=geometry,source_sha256={str(p):sha(p) for p in sources+[shim]},classpath_sha256={p:sha(p) for p in command[command.index('-classpath')+1].split(':')},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='Actual recompiled local Vitis configuration classes and source shim geometry. Separate stream-engine reference generation uses original complete sources. Native Vitis compilation and end-to-end transport remain unimplemented.')
(work/'vitis-geometry-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(geometry)

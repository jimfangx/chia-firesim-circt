from pathlib import Path
import gzip,hashlib,json
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';dest=root/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/MultiFASEDXbar';dest.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
build=json.loads((w/'reference-scalac.json').read_text());rows=json.loads((w/'reference-generations.json').read_text());assert build['returncode']==0 and len(rows)==8
oracles=[]
for row in rows:
 assert row['returncode']==row['lowering_returncode']==0
 source=w/'reference'/f"count{row['count']}-{row['channels']}ch"/'source.sv';name=f"count{row['count']}-{row['channels']}ch.sv.gz";output=dest/name;output.write_bytes(gzip.compress(source.read_bytes(),mtime=0));oracles.append({'models':row['count'],'channels':row['channels'],'file':name,'sha256':sha(output),'uncompressed_sha256':sha(source),'generation':row})
cmd=build['command'];jars={str(Path(p).relative_to(root)) if Path(p).is_relative_to(root) else p:sha(Path(p)) for p in cmd[cmd.index('-classpath')+1].split(':')};toolchain={str(Path(p)):sha(Path(p)) for p in cmd[cmd.index('-cp')+1].split(':')};toolchain.update({str(root/'.conda-env/riscv-tools/bin/firtool'):sha(root/'.conda-env/riscv-tools/bin/firtool')});plugin=next(p.split(':',1)[1] for p in cmd if p.startswith('-Xplugin:'));toolchain[plugin]=sha(Path(plugin))
record={'format':1,'source_scope':'Complete original AXI4Xbar.scala, AXI4Buffer.scala and TLArbiter source recompiled with Scala 2.13.10/Chisel 3.6.1. The wrapper connects LoadMem plus constructor-sized target masters to independent default-buffered physical channels at post-translation/post-width-conversion cuts. TLXbar.assignRanges and diplomacy are provided by the recorded cached Rocket Chip jar. Isolated compilation, not a full SBT assembly or complete simulator.','source_sha256':build['source_sha256'],'dependency_sha256':jars,'toolchain_sha256':toolchain,'scalac_command':cmd,'oracles':oracles}
(dest/'provenance.json').write_text(json.dumps(record,indent=2)+'\n');(dest/'.gitignore').write_text('!*.sv.gz\n')
print(json.dumps({'references':len(oracles),'provenance_sha256':sha(dest/'provenance.json')},indent=2))

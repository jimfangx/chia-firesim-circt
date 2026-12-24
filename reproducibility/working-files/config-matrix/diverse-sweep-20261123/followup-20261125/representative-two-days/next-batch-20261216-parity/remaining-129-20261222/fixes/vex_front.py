from retry import *
import shlex,hashlib
build=D/'vex-build'
gen=build/'rtl'
gen.mkdir(exist_ok=True)
src=ROOT/'generators/vexiiriscv/src/main/scala/vexiiriscv/VexiiRiscvBlackbox.scala'
target='chipyard.VexiiRiscvConfig'
orig=RUN/'inputs'/target
args=next(l.split('args: ',1)[1] for l in (orig/'stdout.log').read_text().splitlines() if 'Running VexiiRiscv generator with args:' in l)
assert args.startswith('Test/runMain vexiiriscv.GenerateTilelink ')
rtl=gen/'VexiiRiscvTilelink.v'
if not rtl.exists():
 cmd=[FRONT['java'],'-Xmx6g','-cp',(build/'classpath').read_text(),*shlex.split(args)[1:]]
 write(gen/'command.json',cmd)
 with (gen/'generate.log').open('w') as f:subprocess.run(cmd,cwd=gen,check=True,stdout=f,stderr=subprocess.STDOUT)
assert rtl.stat().st_size>0
print(rtl,rtl.stat().st_size,flush=True)
# Consume the exact generated RTL only for a frontend requesting the identical argument vector.
source=src.read_text()
start=source.index('  val proc = Process(')
end=source.index('\n}',start)
source=source[:start]+'  require(args == '+json.dumps(args)+')\n  addPath('+json.dumps(str(rtl))+')'+source[end:]
patch=build/src.name
patch.write_text(source)
classes=build/'classes'
classes.mkdir(exist_ok=True)
cmd=read(LOCAL/'tacit-canonical-frontend-reproduction-20261123/build-result.json')['command'][:8]
cmd[6]=FRONT['frontend']
subprocess.run(cmd+['-d',str(classes),str(patch)],check=True,cwd=ROOT)
spec=copy.deepcopy(data['frontends'][target])
d=D/'direct'/target
spec['command'][3]=str(classes)+':'+spec['command'][3]
spec['command'][6]=str(d)
# Dedicated working area. The input is immutable throughout Chipyard elaboration.
result=matrix.execute(spec['command'],d,600,env)
result.update(target=target,configs=spec['configs'],frontend_sha256=FRONT['frontend_sha256'],adapter_sha256=matrix.digest(patch),rtl_sha256=matrix.digest(rtl),input_schema=matrix.INPUT_SCHEMA)
write(d/'elaboration.json',result)
require(result['returncode']==0,result['stderr_tail'][-1400:])
products,resources=matrix.snapshot_blackboxes(d)
for name in ('FireSim.fir','FireSim.anno.json'):products[name]=matrix.digest(d/name)
require(matrix.digest(rtl) in products.values(),'missing Vexii RTL')
result.update(products=products,resources=resources,status='elaborated')
write(d/'result.json',result)
print(inspect_inputs(d,target),flush=True)

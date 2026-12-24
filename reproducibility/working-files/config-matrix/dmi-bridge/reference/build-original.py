import hashlib,json,subprocess,shutil
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path('/scratch/jfx/fsim-circt'); OUT=ROOT/'.local/config-matrix/dmi-bridge/reference'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
old=json.loads((ROOT/'.local/config-matrix/multi-tsi/reference-scalac.json').read_text())['command']
cmd=old[:old.index('-d')+1]+[str(OUT/'classes')]
sources=[ROOT/s for s in ['sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala','sims/firesim/sim/midas/src/main/scala/midas/widgets/Lib.scala','sims/firesim/sim/midas/src/main/scala/midas/widgets/Bridge.scala','generators/firechip/bridgeinterfaces/src/main/scala/DMI.scala','generators/firechip/goldengateimplementations/src/main/scala/DMIBridge.scala','automation/config_matrix/reference/DMIBridgeReference.scala']]
cmd+=list(map(str,sources));(OUT/'classes').mkdir(exist_ok=True)
cp=cmd[cmd.index('-classpath')+1]
deps=[Path(x) for x in cp.split(':')]+[Path(x) for x in cmd[cmd.index('-cp')+1].split(':')]+[Path(next(x for x in cmd if x.startswith('-Xplugin:')).split(':',1)[1])]
inputs={str(p):sha(p) for p in dict.fromkeys(sources+deps)}
for p in sources:
 dst=OUT/'source'/p.relative_to(ROOT);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst)
write(OUT/'compile-start.json',{'command':cmd,'input_sha256':inputs,'started_utc':datetime.now(timezone.utc).isoformat()})
with (OUT/'compile.log').open('w') as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
compile_result={'command':cmd,'input_sha256':inputs,'returncode':r.returncode,'inputs_unchanged':all(sha(p)==h for p,h in inputs.items())}
write(OUT/'compile.json',compile_result)
assert r.returncode==0 and compile_result['inputs_unchanged'],compile_result['returncode']
cases=[('addr1-none','1','12','none','0'),('addr7-library-memory','7','25','MainMemory_0','-2147483648'),('addr12-none','12','32','none','0'),('addr32-positive-offset','32','32','MainMemory_0','4294967296'),('mixed-four','1,7,12,32','25','MainMemory_0','-2147483648'),('two-none','7,7','12','none','0'),('addr33-upstream-rejection','33','25','none','0')]
results=[]
for name,widths,ctrl,region,offset in cases:
 out=OUT/name;out.mkdir(exist_ok=True)
 command=[cmd[0],'-Xmx2G','-cp',str(OUT/'classes')+':'+cp,'GenerateDMIBridgeReference',str(out),widths,ctrl,region,offset]
 with (out/'generation.log').open('w') as log:r=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
 expected=name=='addr33-upstream-rejection'
 products={p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.fir','.h','.tsv','.json']}
 passed=(r.returncode!=0 and 'requirement failed' in (out/'generation.log').read_text()) if expected else r.returncode==0 and all((out/x).is_file() for x in ['DMIBridgeReference.v','registers.tsv','reference.const.h'])
 results.append({'name':name,'widths':[int(x) for x in widths.split(',')],'control_address_bits':int(ctrl),'region':None if region=='none' else region,'memory_offset':int(offset),'command':command,'returncode':r.returncode,'expected_upstream_rejection':expected,'passed':passed,'products':products})
 write(OUT/'runs.json',{'cases':results,'planned_cases':len(cases),'all_invocations_finished':False});print(name,r.returncode,passed,flush=True)
 assert passed,name
write(OUT/'runs.json',{'cases':results,'planned_cases':len(cases),'all_invocations_finished':True,'inputs_unchanged':all(sha(p)==h for p,h in inputs.items()),'scope':'Reference generation from unchanged original DMI implementation, not native DMI support or target compilation.'})

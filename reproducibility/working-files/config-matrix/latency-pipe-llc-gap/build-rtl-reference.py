from pathlib import Path
import hashlib,json,subprocess,sys

root=Path('/scratch/jfx/fsim-circt')
out=Path(__file__).resolve().parent/(sys.argv[1] if len(sys.argv)>1 else 'rtl-reference')
out.mkdir(exist_ok=False)
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
previous=json.loads((out.parent.parent/'fcfs-llc/reference-scalac-complete.json').read_text())
base=previous['command'][:previous['command'].index('-d')]
classes=out/'classes';classes.mkdir()
src=root/'sims/firesim/sim/midas/src/main/scala'
sources=[src/p for p in ['midas/widgets/Widget.scala','midas/widgets/Lib.scala',
 'midas/models/dram/FASEDMemoryTimingModel.scala','midas/models/dram/TimingModel.scala',
 'midas/models/dram/LatencyBandwidthPipe.scala','configs/FASEDTargetConfigs.scala',
 'midas/models/dram/LastLevelCache.scala']]
sources += [root/'automation/config_matrix/reference'/p for p in [
 'LatencyPipeLLCReference.scala','LatencyPipeLLCProgrammingReference.scala']]
source_hashes={str(p):digest(p) for p in sources}
classpath=base[base.index('-classpath')+1]
classpaths={p:digest(p) for p in classpath.split(':')}
protected=[root/'.classpath_cache/firechip.jar',root/'.local/goldengate-circt-tests/goldengate-print-binding-test']
protected_hashes={str(p):digest(p) for p in protected}
command=base+['-d',str(classes)]+list(map(str,sources))
record={'command':command,'source_sha256':source_hashes,'classpath_sha256':classpaths,
 'protected_sha256':protected_hashes,'runs':[],'complete':False,
 'scope':'Original source LatencyPipe timing RTL and actual Widget programming schema, including LLC+SplitTransaction composition. Native integration remains pending.'}
def save(): (out/'generation.json').write_text(json.dumps(record,indent=2)+'\n')
save()
with (out/'compile.log').open('w') as log:
 run=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['compile_returncode']=run.returncode;save()
assert run.returncode==0,(out/'compile.log').read_text()[-5000:]
record['class_sha256']={str(p):digest(p) for p in classes.rglob('*.class')};save()
for addr,flight,llc in [(32,10,True),(32,32,True),(35,10,True),(35,32,True),(32,10,False)]:
 for kind,main in [('timing','GenerateLatencyPipeLLCReference'),('programming','GenerateLatencyPipeLLCProgrammingReference')]:
  dest=out/f'{kind}-a{addr}-p{flight}-llc{int(llc)}';dest.mkdir()
  cmd=[command[0],'-Xmx3G','-cp',str(classes)+':'+classpath,main,str(dest),str(addr),str(flight),str(llc).lower()]
  with (dest/'generation.log').open('w') as log:
   run=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
  row={'kind':kind,'addr_bits':addr,'capacity':flight,'llc':llc,'command':cmd,'returncode':run.returncode,
   'products':{str(p):digest(p) for p in dest.iterdir() if p.is_file()}}
  record['runs'].append(row);save()
  assert run.returncode==0,(dest/'generation.log').read_text()[-5000:]
  if kind=='programming':
   catalogue=json.loads((dest/'catalogue.json').read_text())
   assert len(catalogue)==(29 if llc else 21)
   row['register_words']=len(catalogue)
  print(kind,addr,flight,llc,'passed',flush=True)
assert all(digest(p)==h for p,h in source_hashes.items())
assert all(digest(p)==h for p,h in protected_hashes.items())
assert all(digest(p)==h for p,h in classpaths.items())
record['complete']=True;record['protected_preserved']=True;record['source_unchanged']=True;save()
print('Original source timing+programming reference complete; native feature pending',flush=True)

from pathlib import Path
import hashlib,json,subprocess

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
previous=json.loads((out.parent.parent/'latency-pipe-llc-gap/rtl-reference-v2/generation.json').read_text())
base=previous['command'][:previous['command'].index('-d')]
classes=out/'classes';classes.mkdir(exist_ok=False)
sources=[Path(p)for p in previous['source_sha256']if not '/automation/config_matrix/reference/'in p]
sources.append(root/'automation/config_matrix/reference/LatencyPipeLLCRoCCReference.scala')
source_hashes={str(p):digest(p)for p in sources}
classpath=base[base.index('-classpath')+1];classpath_hashes={p:digest(p)for p in classpath.split(':')}
command=base+['-d',str(classes)]+list(map(str,sources))
record={'command':command,'source_sha256':source_hashes,'classpath_sha256':classpath_hashes,
 'complete':False,'source_unchanged':False,'runs':[],'scope':'Two exact original RoCC FASED timing interfaces, including raw flight128 capped32 and externalMMIO31-bit/flight20/32-beat transfers.'}
def save():(out/'generation.json').write_text(json.dumps(record,indent=2)+'\n')
save()
with (out/'compile.log').open('w')as log:run=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['compile_returncode']=run.returncode;save();assert run.returncode==0,(out/'compile.log').read_text()[-4000:]
record['class_sha256']={str(p):digest(p)for p in classes.rglob('*.class')};save()
for addr,flight,beats,base_address in [(32,128,8,0x80000000),(31,20,32,0x60000000)]:
 dest=out/f'timing-a{addr}-p{min(32,flight)}';dest.mkdir()
 cmd=[command[0],'-Xmx3G','-cp',str(classes)+':'+classpath,'GenerateLatencyPipeLLCRoCCReference',str(dest),str(addr),str(flight),str(beats)]
 with (dest/'generation.log').open('w')as log:run=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record['runs'].append({'kind':'timing','addr_bits':addr,'capacity':min(32,flight),'llc':True,
  'raw_max_flight':flight,'max_beats':beats,'address_base':base_address,'id_reuse':8,
  'source_filename':'LatencyPipeLLCRoCCReference.v','command':cmd,'returncode':run.returncode,
  'products':{str(p):digest(p)for p in dest.iterdir()if p.is_file()}});save()
 assert run.returncode==0,(dest/'generation.log').read_text()[-4000:]
 print('Original RoCC timing reference',addr,flight,beats,'generated',flush=True)
assert all(digest(p)==h for p,h in source_hashes.items())
record['complete']=True;record['source_unchanged']=True;save()

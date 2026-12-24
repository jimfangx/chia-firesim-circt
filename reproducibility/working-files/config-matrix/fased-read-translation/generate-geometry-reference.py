from pathlib import Path
import json,subprocess,hashlib
out=Path('.local/config-matrix/fased-read-translation').resolve()
build=out/'reference-scalac.json'; data=json.loads(build.read_text()); assert data['returncode']==0
cmd=data['command']; classpath=str(out/'reference-classes')+':'+cmd[cmd.index('-classpath')+1]; rows=[]
for capacity,bits,beats,reuse in [(5,8,1,2048),(10,16,3,256),(3,32,16,64),(5,128,1,128),(10,256,3,64),(3,512,256,64),(5,1024,8,64)]:
 folder=out/f'source-p{capacity}-b{beats}-r{reuse}-d{bits}';folder.mkdir(exist_ok=True)
 args=[cmd[0],'-Xmx2G','-cp',classpath,'GenerateFASEDReadEgressReference',str(folder),str(bits),str(capacity),str(beats),str(reuse)]
 with (folder/'generation.log').open('w') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=180)
 row={'capacity':capacity,'read_beats':beats,'id_reuse':reuse,'data_bits':bits,'command':args,'returncode':r.returncode,'products':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file()}}
 rows.append(row)
 (out/'geometry-reference-generation.json').write_text(json.dumps({'scalac_receipt_sha256':hashlib.sha256(build.read_bytes()).hexdigest(),'rows':rows},indent=2)+'\n')
 assert r.returncode==0, str(folder/'generation.log')
 text=(folder/'ReadEgress.v').read_text();assert 'module ReorderBuffer' in text and 'module FreeList' in text
 print('Generated actual source',folder.name,flush=True)

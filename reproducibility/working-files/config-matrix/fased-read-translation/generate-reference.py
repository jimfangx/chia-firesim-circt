from pathlib import Path
import json,subprocess,hashlib
out=Path('.local/config-matrix/fased-read-translation').resolve();build=out/'reference-scalac.json';data=json.loads(build.read_text());assert data['returncode']==0;cmd=data['command'];classpath=str(out/'reference-classes')+':'+cmd[cmd.index('-classpath')+1];rows=[]
for capacity in [1,3,16,32]:
 folder=out/f'source-p{capacity}-b8-r64-d64';folder.mkdir(exist_ok=True)
 args=[cmd[0],'-Xmx2G','-cp',classpath,'GenerateFASEDReadEgressReference',str(folder),'64',str(capacity),'8','64']
 with (folder/'generation.log').open('w') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=180)
 row={'capacity':capacity,'read_beats':8,'id_reuse':64,'data_bits':64,'command':args,'returncode':r.returncode,'products':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file()}}
 rows.append(row)
 if r.returncode:
  (out/'reference-generation.json').write_text(json.dumps({'scalac_receipt_sha256':hashlib.sha256(build.read_bytes()).hexdigest(),'rows':rows},indent=2)+'\n');raise RuntimeError(str(folder/'generation.log'))
 text=(folder/'ReadEgress.v').read_text();assert 'module ReorderBuffer' in text and 'module FreeList' in text;print('Generated actual source ReadEgress with',capacity,'physical IDs',flush=True)
(out/'reference-generation.json').write_text(json.dumps({'scalac_receipt_sha256':hashlib.sha256(build.read_bytes()).hexdigest(),'rows':rows},indent=2)+'\n')

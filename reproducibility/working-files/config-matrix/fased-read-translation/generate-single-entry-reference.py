from pathlib import Path
import json,subprocess,hashlib
base=Path('.local/config-matrix/fased-read-translation').resolve();out=base/'single-entry-fixed';out.mkdir(exist_ok=True)
receipt=base/'reference-scalac-single-entry.json';d=json.loads(receipt.read_text());assert d['returncode']==0
cmd=d['command'];cp=str(base/'reference-single-entry-classes')+':'+cmd[cmd.index('-classpath')+1];rows=[]
oldrows=json.loads((base/'reference-generation.json').read_text())['rows']+json.loads((base/'geometry-reference-generation.json').read_text())['rows']
for row in oldrows:
 n,b,beats,reuse=[row[k] for k in ['capacity','data_bits','read_beats','id_reuse']]
 folder=out/f'source-p{n}-b{beats}-r{reuse}-d{b}';folder.mkdir(exist_ok=True)
 args=[cmd[0],'-Xmx2G','-cp',cp,'GenerateFASEDReadEgressReference',str(folder),str(b),str(n),str(beats),str(reuse)]
 with (folder/'generation.log').open('w') as log:r=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,timeout=180)
 assert r.returncode==0,str(folder)
 rows.append({k:row[k] for k in ['capacity','data_bits','read_beats','id_reuse']}|{'returncode':0,'command':args,'products':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file()}})
 (out/'reference-generation.json').write_text(json.dumps({'source_sha256':d['source_sha256'],'scalac_receipt_sha256':hashlib.sha256(receipt.read_bytes()).hexdigest(),'rows':rows},indent=2)+'\n')
 print(folder.name,flush=True)

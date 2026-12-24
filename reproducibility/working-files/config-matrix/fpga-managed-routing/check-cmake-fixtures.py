from pathlib import Path
import subprocess,json,hashlib,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';binary=r/'.local/goldengate-circt-tests/goldengate-fpga-managed-control-routing-test';emitter=r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test';build=json.loads((w/'cmake-build.json').read_text());assert hashlib.sha256(binary.read_bytes()).hexdigest()==build['binary_sha256'][str(binary)];results=[]
for row in json.loads((w/'integration-generation.json').read_text())['cases']:
 label=row['label'];old=w/'integration'/label;out=w/'cmake-fixtures'/label;out.mkdir(parents=True,exist_ok=True)
 commands=[[str(binary),str(out/'native'),str(row['address_bits']),str(row['id_bits']),str(old/'registration.tsv'),str(old/'sources.tsv')],[str(emitter),str(out/'native.mlir'),str(out/'native.sv')]]
 for stage,cmd in zip(['generate','emit'],commands):
  with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
  assert p.returncode==0,(label,stage,(out/(stage+'.log')).read_text()[-2000:])
 products={};path_only={}
 for suffix in ['mlir','sv','regions.tsv','engine.const.h']:
  a=out/('native.'+suffix);b=old/('native.'+suffix)
  if a.read_bytes()==b.read_bytes():products[str(b)]=hashlib.sha256(a.read_bytes()).hexdigest();continue
  assert suffix=='sv',(label,suffix)
  def normalize(text,path):
   for line in text.splitlines():
    if path in line:assert '//' in line and line.index(path)>line.index('//'),line
   return text.replace(path,'<INPUT-MLIR>')
  assert normalize(a.read_text(),str(out/'native.mlir'))==normalize(b.read_text(),str(old/'native.mlir')),(label,suffix)
  path_only[str(b)]=dict(original_sha256=hashlib.sha256(b.read_bytes()).hexdigest(),replay_sha256=hashlib.sha256(a.read_bytes()).hexdigest(),difference='input MLIR filename in source location comments only')
 results.append(dict(label=label,commands=commands,byte_identical_products=products,path_only_products=path_only));print(label,'official CMake fixture: three byte-identical products; RTL differs only in source filename comments',flush=True)
(w/'cmake-fixture-verification.json').write_text(json.dumps(dict(passed=True,cases=results,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),emitter_sha256=hashlib.sha256(emitter.read_bytes()).hexdigest(),producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')

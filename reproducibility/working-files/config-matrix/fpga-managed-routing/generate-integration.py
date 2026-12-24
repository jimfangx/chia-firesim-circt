from pathlib import Path
import hashlib,json,os,shutil,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-routing';control=r/'.local/config-matrix/fpga-managed-control';router=r/'.local/config-matrix/fpga-managed-router';old=json.loads((control/'reference-scalac.json').read_text());fresh=json.loads((router/'reference-scalac.json').read_text());cp=str(control/'reference-classes')+':'+fresh['runtime_classpath'];env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','');rows=[]
for label,address,ids in [('vitis-control',12,1),('alveo-control',25,12),('f2-control',32,12)]:
 out=w/'integration'/label;out.mkdir(parents=True,exist_ok=True)
 for src,dst in [('production.registration.tsv','registration.tsv'),('production.sources.tsv','sources.tsv')]:shutil.copy2(control/src,out/dst)
 commands=[[str(w/'routing-probe'),str(out/'native'),str(address),str(ids),str(out/'registration.tsv'),str(out/'sources.tsv')],[str(r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test'),str(out/'native.mlir'),str(out/'native.sv')],[old['command'][0],'-Xmx3G','-cp',cp,'GenerateFPGAManagedControlReference',str(out),str(address),str(ids),str(out/'registration.tsv'),str(out/'sources.tsv')]]
 for stage,cmd in zip(['native','emit','source'],commands):
  with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
  assert p.returncode==0,(label,stage,(out/(stage+'.log')).read_text()[-2500:])
 row=dict(label=label,address_bits=address,id_bits=ids,commands=commands,source_class_binding=[str(control/'reference-scalac.json'),str(router/'reference-scalac.json')],products_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [out/'registration.tsv',out/'sources.tsv',out/'native.mlir',out/'native.sv',out/'native.regions.tsv',out/'native.engine.const.h',out/'source-engine.const.h',out/'FPGAManagedControlReference.v']});(out/'generation.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print('integration generated',label,flush=True)
(w/'integration-generation.json').write_text(json.dumps(dict(passed=True,cases=rows),indent=2)+'\n')

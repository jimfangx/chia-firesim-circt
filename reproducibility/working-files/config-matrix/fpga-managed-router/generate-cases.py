from pathlib import Path
import hashlib,json,os,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-router';ref=json.loads((w/'reference-scalac.json').read_text());assert ref['returncode']==0;rows=[]
env=dict(os.environ);env['PATH']=str(r/'.conda-env/bin')+':'+env.get('PATH','')
for label,n,address,ids in [('single',1,12,1),('triple',3,12,1),('seventeen',17,12,1),('full-tags',3,25,6),('split-tags',3,25,12),('high-address',3,64,1)]:
 out=w/'cases'/label;out.mkdir(parents=True,exist_ok=True);base=1<<33 if address==64 else 64
 regions=out/'regions.tsv';regions.write_text(''.join(f'bank{i}\t{base+128*i}\t64\n' for i in range(n)))
 cmds=[[str(w/'router-probe'),str(out/'native.mlir'),str(address),str(ids),str(regions)],[str(r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test'),str(out/'native.mlir'),str(out/'native.sv')],[ref['command'][0],'-Xmx3G','-cp',ref['runtime_classpath'],'GenerateFPGAManagedControlRouterReference',str(out),str(address),str(ids),str(regions)]]
 for stage,cmd in zip(['native','emit','source'],cmds):
  with (out/(stage+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
  assert p.returncode==0,(label,stage,p.returncode,(out/(stage+'.log')).read_text()[-2000:])
 row=dict(label=label,slaves=n,address_bits=address,id_bits=ids,base=base,commands=cmds,products_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [regions,out/'native.mlir',out/'native.sv',out/'FPGAManagedControlRouterReference.v']});(out/'generation.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print('generated',label,flush=True)
(w/'generation.json').write_text(json.dumps(dict(passed=True,cases=rows),indent=2)+'\n')

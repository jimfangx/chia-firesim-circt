from pathlib import Path
import json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
paths=list((r/'.local/config-matrix/host-id-reuse-nomem-20261120').glob('rows/*/result.json'));assert len(paths)==1;receipt=paths[0];row=json.loads(receipt.read_text());assert row['status']=='compiled';compiler=json.loads((w/'compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256'];cmd=row['command'].copy();cmd[0]=compiler['path'];out=w/'nomem-unused-id-setting';cmd[cmd.index('--output-dir')+1]=str(out);cmd.append('--host-memory-id-reuse=16,8')
with(w/'nomem-unused-id-setting.log').open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert run.returncode==0
products,error=matrix.complete_files(out,'vcu118');assert not error and products.keys()==row['products'].keys();groups={};old=receipt.parent/'candidate'
for name,h in row['products'].items():
 assert matrix.digest(old/name)==h
 if products[name]==h:groups[name]='identical';continue
 assert name.endswith(('.json','.f')),name
 assert(old/name).read_text().replace(str(old),'<OUTPUT>')==(out/name).read_text().replace(str(out),'<OUTPUT>'),name;groups[name]='output_path_only'
proof={'passed':True,'target':row['target'],'platform':'vcu118','frontend_sha256':row['frontend_sha256'],'compiler':compiler,'source_receipt':str(receipt),'source_receipt_sha256':matrix.digest(receipt),'command':cmd,'products':products,'classifications':groups,'scope':'No-memory source configuration ignores an otherwise wider indexed-ID setting, preserving every hardware/driver product.'};matrix.write_json(w/'nomem-unused-setting.json',proof);print('Fresh no-memory profile ignores unused ID setting, products',groups,flush=True)

from pathlib import Path
import hashlib,json,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import compare
from verify_blackboxes import audit
inventory=root/'.local/config-matrix/spi-public-frontend-20261122/inventory.json';manifest=json.loads(inventory.read_text())
compiler=json.loads((root/'.local/config-matrix/hls-external-dependencies-v2-20261122/compiler.json').read_text())
assert matrix.digest(manifest['frontend'])==manifest['frontend_sha256'] and matrix.digest(compiler['path'])==compiler['sha256']
targets=['chipyard.LargeSPIFlashROMRocketConfig','chipyard.SmallSPIFlashRocketConfig','chipyard.ManyPeripheralsRocketConfig']
pins={str(p):matrix.digest(p) for p in [Path(__file__),inventory,root/'automation/config_matrix/spi_flash_frontend.py',root/'automation/config_matrix/reference/spi_flash/SPIFlashBridge.scala']}
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--baseline','--platform','f2','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
for target in targets:cmd+=['--target',target]
record={'status':'running','command':cmd,'input_sha256':pins,'full_matrix_complete':False,'scope':'Actual reusable public frontend tool plus canonical reference SPI adapter, all3original targets, F2 native/SDK/resources and original DigitalTop comparisons. Distinct new frontend epoch; prior private30platform proof remains separately attributed.'}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'verification.json',record)
save()
with (out/'native.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['native_returncode']=r.returncode;save();assert r.returncode==0
cmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
with (out/'sdk.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['sdk_returncode']=r.returncode;save();assert r.returncode==0
rows=[]
for f in out.glob('rows/*/result.json'):
 row=json.loads(f.read_text());assert row['status']=='compiled' and row['platform']=='f2' and row['target'] in targets
 source=Path(row['input_dir']);name=row['target'].rsplit('.',1)[-1]
 original=root/'.local/config-matrix/spi-flash-frontend-20261122/elaborations'/(name+'-original')/'FireSim.fir'
 proof=compare(original,source/'FireSim.fir','DigitalTop');assert proof['status']=='passed'
 matrix.write_json(out/(name+'-digitaltop-comparison.json'),proof)
 resources=audit(source/'FireSim.fir',source/'FireSim.anno.json',f.parent/'candidate');assert resources['status']=='passed'
 meta=list(source.glob('*.spiflash.json'));assert len(meta)==1
 rows.append({'target':row['target'],'row_id':row['row_id'],'receipt_sha256':matrix.digest(f),
              'identical_DigitalTop_definitions':proof['identical_reachable_definitions'],'spi_metadata':json.loads(meta[0].read_text()),'resources':resources})
assert len(rows)==3 and {r['target'] for r in rows}==set(targets)
record.update(status='passed',all_invocations_finished=True,verified_cells=3,rows=rows);save()
print('Reusable public SPI frontend: all3original F2 configurations, SDK/resources and DigitalTop verified',flush=True)

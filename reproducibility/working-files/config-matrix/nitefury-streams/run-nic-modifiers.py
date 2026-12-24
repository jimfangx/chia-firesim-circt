from pathlib import Path
import fcntl,hashlib,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/nitefury-streams';manifest=json.loads((root/'.local/config-matrix/catalog-platform-scala/inventory.json').read_text());target=next(t for t in manifest['targets'] if t['name']=='chipyard.RocketConfig');env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','');runs=[]
original_input=next(p for p in (root/'.local/config-matrix/lbp32-native/inputs').iterdir() if json.loads((p/'result.json').read_text()).get('target')=='chipyard.RocketConfig')
original_fased=next(a['widgetConstructorKey'] for a in json.loads((original_input/'FireSim.anno.json').read_text()) if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel')
original_address=original_fased['axi4Edge']['address']
for count in [1,2]:
 folder=work/f'nic{count}';source=folder/'input';source.mkdir(parents=True,exist_ok=True)
 configs=target['configs'][:];configs.insert(-1,'firechip.chip.WithNIC')
 if count==2:configs.insert(-1,'icenet.WithTwoIceNIC')
 command=[manifest['java'],'-Xmx4G','-cp',manifest['frontend'],'chipyard.Generator','--target-dir',str(source),'--name','FireSim','--top-module','firechip.chip.FireSim','--configs',','.join(configs)]
 receipt=source/'result.json'
 if receipt.exists():
  result=json.loads(receipt.read_text());assert result['configs']==configs and result['frontend_sha256']==manifest['frontend_sha256']
 else:
  with (root/'.local/config-matrix/frontend.lock').open('w') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);result=matrix.execute(command,source,900,env)
   if result['returncode']==0:
    products,resources=matrix.snapshot_blackboxes(source);products.update({name:matrix.digest(source/name) for name in ['FireSim.fir','FireSim.anno.json']});result.update(products=products,resources=resources)
  result.update(configs=configs,frontend_sha256=manifest['frontend_sha256'],input_schema=3,source_scope='Explicit WithNIC/WithTwoIceNIC modifiers applied to original RocketConfig, retaining its original memory and clocks; additional modifier combinations beyond the fixed named-target inventory.')
  receipt.write_text(json.dumps(result,indent=2)+'\n')
 assert result['returncode']==0,result
 annotations=json.loads((source/'FireSim.anno.json').read_text());bridges=[a for a in annotations if 'widgetClass' in a];nic=[a for a in bridges if 'SimpleNICBridge' in a['widgetClass']];assert len(nic)==count
 fased=[a['widgetConstructorKey'] for a in bridges if a['widgetClass']=='midas.models.FASEDMemoryTimingModel'];assert len(fased)==1
 address=fased[0]['axi4Edge']['address'];span=max(a['base']|a['mask'] for a in address)-min(a['base'] for a in address)+1;assert address==original_address,(address,original_address)
 runs.append({'count':count,'input':str(source),'original_rocket_memory_bytes':span,'configs':configs,'source_receipt_sha256':matrix.digest(receipt)});print('NIC modifier source',count,'elaborated with original memory bytes',span,flush=True)
(work/'nic-modifier-inputs.json').write_text(json.dumps(runs,indent=2)+'\n')

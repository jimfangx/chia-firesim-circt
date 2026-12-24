from pathlib import Path
import json,os,subprocess,sys,time
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
inventory=r/'.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json';manifest=json.loads(inventory.read_text());out=r/'.local/config-matrix/library-rocket-native-v2-20261120';targets=sys.argv[1:]or['freechips.rocketchip.system.DefaultConfig'];assert matrix.digest(manifest['frontend'])==manifest['frontend_sha256'];before={str(r/p):v for p,v in manifest['library_source_inputs'].items()};assert all(matrix.digest(p)==v for p,v in before.items());env=dict(os.environ);env['RISCV']=str(r/'.conda-env/riscv-tools');env['PATH']=str(r/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','');records=[]
# These original Chisel Rocket systems do not use vendor source preprocessors.
# DTB uses stdin/stdout pipes (DeviceTree.scala:DTB.apply), the boot ROM is read
# from the original working directory, and all emitted artifacts use target-dir.
# Their independent generation therefore does not write the shared vendor paths
# protected by the generic frontend.lock. RoCC/vendor configs are not admitted.
allowed={'DefaultConfig','DefaultRV32Config','Edge32BitConfig','Edge128BitConfig','TinyConfig','MMIOPortOnlyConfig','DualChannelConfig','DefaultSmallConfig'}
for name in targets:
 assert name.rsplit('.',1)[-1]in allowed,name;target=next(t for t in manifest['targets']if t['name']==name);key=matrix.input_identity(manifest,target);directory=out/'inputs'/key;directory.mkdir(parents=True,exist_ok=True);receipt=directory/'result.json';assert not receipt.exists(),'Refusing to overwrite a frontend receipt'
 command=[manifest['java'],'-Xmx4G','-cp',manifest['frontend'],'chipyard.Generator','--target-dir',str(directory),'--name','FireSim','--top-module',manifest['library_top_module'],'--configs',','.join(target['configs'])];start=time.monotonic();cwd=r/'generators/rocket-chip'
 with(directory/'stdout.log').open('w')as stdout,(directory/'stderr.log').open('w')as stderr:
  run=subprocess.run(command,cwd=cwd,env=env,stdout=stdout,stderr=stderr)
 products={p:matrix.digest(directory/p)for p in ['FireSim.fir','FireSim.anno.json']if(directory/p).is_file()and(directory/p).stat().st_size};extra,resources=({},[])
 if run.returncode==0:
  oldroot=matrix.ROOT;matrix.ROOT=cwd
  try:extra,resources=matrix.snapshot_blackboxes(directory)
  finally:matrix.ROOT=oldroot
 products.update(extra);products={name:matrix.digest(directory/name)for name in products};row={'command':command,'working_directory':str(cwd),'returncode':run.returncode,'seconds':round(time.monotonic()-start,3),'target':name,'configs':target['configs'],'products':products,'input_schema':matrix.INPUT_SCHEMA,'resources':resources,'frontend_top_module':manifest['library_top_module'],'status':'elaborated'if run.returncode==0 and'FireSim.fir'in products and'FireSim.anno.json'in products else'elaboration_failed','source_inputs_unchanged':all(matrix.digest(p)==v for p,v in before.items()),'isolated_source_policy':'Chisel-only original Rocket; no shared vendor preprocessing; DTB stdin/stdout; original boot ROM read-only.'};matrix.write_json(receipt,row);assert row['source_inputs_unchanged'];records.append({'receipt':str(receipt),'receipt_sha256':matrix.digest(receipt),'status':row['status']});matrix.write_json(w/'elaborations.json',{'frontend_sha256':manifest['frontend_sha256'],'cases':records});print('Original library target',name,row['status'],run.returncode,flush=True)
 if run.returncode:print((directory/'stderr.log').read_text()[-4000:],flush=True)

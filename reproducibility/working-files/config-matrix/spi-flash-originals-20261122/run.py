from pathlib import Path
import fcntl,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
inventory=root/'.local/config-matrix/chipyard-adapter-inventory-v3-20261122/inventory.json';manifest=json.loads(inventory.read_text())
names=['chipyard.LargeSPIFlashROMRocketConfig','chipyard.SmallSPIFlashRocketConfig','chipyard.ManyPeripheralsRocketConfig']
sources=[root/p for p in ['generators/testchipip/src/main/scala/spi/SimSPIFlash.scala','generators/testchipip/src/main/resources/testchipip/vsrc/SimSPIFlashModel.sv','generators/testchipip/src/main/resources/testchipip/vsrc/SPIFlashMemCtrl.sv','generators/testchipip/src/main/resources/testchipip/vsrc/plusarg_file_mem.sv','generators/testchipip/src/main/resources/testchipip/csrc/plusarg_file_mem.cc','generators/testchipip/src/main/resources/testchipip/csrc/plusarg_file_mem.h','generators/chipyard/src/main/scala/config/PeripheralDeviceConfigs.scala','generators/chipyard/src/main/scala/iobinders/IOBinders.scala','generators/chipyard/src/main/scala/harness/HarnessBinders.scala']]
pins={str(p):matrix.digest(p) for p in sources+[inventory,Path(manifest['frontend']),Path(__file__)]}
record={'input_sha256':pins,'frontend_sha256':manifest['frontend_sha256'],'elaborations':[],'all_invocations_finished':False,'scope':'Original SPI flash target configurations on their unmodified source TestHarness, with no FireSim IO factory or bridge substitutions. This establishes reference target hardware and original SPI host file-memory semantics. Source host DPI models do not establish target ineligibility; FireSim digital pin adaptation and memory bridge remain required pending work.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'elaboration-results.json',record)
save();env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
for target in names:
 dest=out/target.rsplit('.',1)[-1];dest.mkdir(exist_ok=False)
 cmd=[manifest['java'],'-Xmx8G','-cp',manifest['frontend'],'chipyard.Generator','--target-dir',str(dest),'--name','FireSim','--top-module','chipyard.harness.TestHarness','--configs',target]
 entry={'target':target,'configs':[target],'command':cmd,'output':str(dest)}
 with (root/'.local/config-matrix/frontend.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);print('Original SPI configuration starting',target,flush=True)
  with (dest/'stdout.log').open('w') as stdout,(dest/'stderr.log').open('w') as stderr:r=subprocess.run(cmd,cwd=root,env=env,stdout=stdout,stderr=subprocess.STDOUT)
  entry['returncode']=r.returncode
  if not r.returncode:
   extra,resources=matrix.snapshot_blackboxes(dest);entry['resources']=resources;entry['products']={n:matrix.digest(dest/n) for n in ['FireSim.fir','FireSim.anno.json']};entry['products'].update(extra)
 record['elaborations'].append(entry);save();print('Original SPI configuration terminal',target,r.returncode,flush=True)
record['all_invocations_finished']=True;save()

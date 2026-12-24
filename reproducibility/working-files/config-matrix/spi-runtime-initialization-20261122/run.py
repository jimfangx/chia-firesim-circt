from pathlib import Path
import hashlib,json,os,resource,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
controller=root/'.local/config-matrix/spi-controller-native-v4-20261122'
reference=root/'automation/config_matrix/reference/spi_flash'
old=root/'.local/config-matrix/spi-flash-host-integration-20261122'
source=root/'.local/config-matrix/spi-flash-host-source-20261122';sdk=root/'sims/firesim/sim/midas/src/main/cc'
load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert load(controller/'verification.json')['status']=='passed'
resource.setrlimit(resource.RLIMIT_CORE,(0,0));env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
pins={str(p):D(p) for p in [Path(__file__),out/'zero.cpp',controller/'compare.cpp',controller/'verification.json']+list(reference.glob('*.h'))}
record={'status':'running','input_sha256':pins,'cases':[],'all_invocations_finished':False,'scope':'Reusable source backend initialization eagerly executes original image/capacity guards before any target MMIO, including zero-cycle runs. Same unchanged original-controller native/direct full14command trace is rechecked with installed reference headers and existing exact RTL libraries. No FPGA execution.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for name,mode in [('large-rom','ro256m'),('small-rw','rw1m')]:
 c=controller/name;n=c/'native-obj';ref=c/'reference-obj';f=source/('obj-'+mode);m=next(x for x in load(source/'verification.json')['cases'] if x['name']==mode)
 flags=['-std=c++17','-O2','-I'+str(reference),'-I'+str(old),'-I'+str(n),'-I'+str(ref),'-I'+str(f),'-I'+str(sdk),'-I'+str(root/'.conda-env/share/verilator/include'),'-I'+str(root/'.conda-env/share/verilator/include/vltstd'),'-DSOURCE_FLASH_CAPACITY='+str(m['capacity_bytes']),'-DSOURCE_FLASH_READONLY='+str(int(m['readonly']))]
 common=[old/'bridges/peek_poke.cc',sdk/'core/widget.cc',sdk/'core/timing.cc',f/'VFlashHostTop__ALL.a',f/'plusarg_file_mem.o',n/'verilated.o',n/'verilated_threads.o',f/'verilated_dpi.o']
 for p in common:pins[str(p)]=D(p)
 entry={'name':name,'steps':[]};record['cases'].append(entry)
 for label,cpp,extra in [('zero',out/'zero.cpp',[]),('controller',controller/'compare.cpp',[n/'VControllerTop__ALL.a',ref/'VSourceController__ALL.a'])]:
  binary=out/(name+'-'+label)
  cmd=[str(root/'.conda-env/bin/x86_64-conda-linux-gnu-c++')]+flags+[str(cpp)]+list(map(str,extra+common))+['-pthread','-latomic','-lgmp','-o',str(binary)]
  with (out/(name+'-'+label+'-build.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  entry['steps'].append({'name':label+'-build','command':cmd,'returncode':r.returncode});save();assert r.returncode==0
 initial=Path(m['initial_image_path']);cases=[('zero-valid','zero',[],True),('zero-missing-image','zero',[],False),('original-controller','controller',[],True)]
 if not m['readonly']:cases.append(('zero-undersized','zero',[],True))
 for label,kind,extra,imagearg in cases:
  image=out/(name+'-'+label+'.bin')
  if label=='zero-undersized':image.write_bytes(bytes(4096))
  else:shutil.copy2(initial,image)
  cmd=[str(out/(name+'-'+kind))]+(['+spiflash0='+str(image)] if imagearg else [])+extra
  with (out/(name+'-'+label+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  text=(out/(name+'-'+label+'.log')).read_text();entry['steps'].append({'name':label,'command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'-'+label+'.log'))});save()
  if label=='zero-missing-image':assert r.returncode!=0 and 'No memory image provided' in text,text
  elif label=='zero-undersized':assert r.returncode!=0 and 'not large enough' in text,text
  else:assert r.returncode==0,text[-3500:]
  if label=='zero-valid':assert 'SOURCE_BACKEND_INITIALIZED_ZERO_CYCLES_NO_MMIO' in text
  print('SPI reusable runtime initialization',name,label,r.returncode,flush=True)
record.update(status='passed',all_invocations_finished=True);save()

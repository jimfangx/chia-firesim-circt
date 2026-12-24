from pathlib import Path
import hashlib,json,os,re,resource,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
prior=root/'.local/config-matrix/spi-controller-native-all3-20261122';installed=root/'automation/config_matrix/reference/spi_flash'
old=root/'.local/config-matrix/spi-flash-host-integration-20261122';source=root/'.local/config-matrix/spi-flash-host-source-20261122';sdk=root/'sims/firesim/sim/midas/src/main/cc'
load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
original=load(prior/'verification.json');assert original['status']=='passed'
archive=load(root/'.local/config-matrix/spi-context-preservation-20261122/source-before/manifest.json')['canonical_to_archive']
archive.update(load(root/'.local/config-matrix/spi-horizon-20261122/source-before/manifest.json')['canonical_to_archive'])
for p,h in original['input_sha256'].items():
 path=archive[p]['archive'] if p in archive else p
 assert D(path)==h,p
assert load(root/'.local/config-matrix/spi-horizon-20261122/after-result.json')['status']=='passed'
resource.setrlimit(resource.RLIMIT_CORE,(0,0));env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
pins={str(p):D(p) for p in [Path(__file__),prior/'compare.cpp',prior/'verification.json',*installed.glob('*.h')]}
record={'status':'running','input_sha256':pins,'cases':[],'all_invocations_finished':False,
 'scope':'Paused-horizon settling and response cache rechecked against all3unchanged original controllers, exact original backend parameter modes, both clock ratios and delayed-response fault. Reuse unchanged, individually hashed actual native/direct RTL model libraries; fresh C++ host code uses the corrected canonical backend. Both previous source backend and coordinator header epochs are archived explicitly.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for name,mode in [('large-rom','ro256m'),('small-rw','rw1m'),('many-peripherals','ro256m')]:
 c=prior/name;n=c/'native-obj';ref=c/'reference-obj';f=source/('obj-'+mode);m=next(x for x in load(source/'verification.json')['cases'] if x['name']==mode)
 flags=['-std=c++17','-O2','-I'+str(c),'-I'+str(installed),'-I'+str(old),'-I'+str(n),'-I'+str(ref),'-I'+str(f),'-I'+str(sdk),'-I'+str(root/'.conda-env/share/verilator/include'),'-I'+str(root/'.conda-env/share/verilator/include/vltstd'),'-DSOURCE_FLASH_CAPACITY='+str(m['capacity_bytes']),'-DSOURCE_FLASH_READONLY='+str(int(m['readonly']))]
 files=[prior/'compare.cpp',old/'bridges/peek_poke.cc',sdk/'core/widget.cc',sdk/'core/timing.cc',n/'VControllerTop__ALL.a',ref/'VSourceController__ALL.a',f/'VFlashHostTop__ALL.a',f/'plusarg_file_mem.o',n/'verilated.o',n/'verilated_threads.o',f/'verilated_dpi.o',c/'layout.h']
 for p in files:pins[str(p)]=D(p)
 binary=out/('controller-'+name);cmd=[str(root/'.conda-env/bin/x86_64-conda-linux-gnu-c++')]+flags+list(map(str,files[:-1]))+['-pthread','-latomic','-lgmp','-o',str(binary)]
 entry={'name':name,'compile_command':cmd,'runs':[]};record['cases'].append(entry)
 with (out/(name+'-build.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 entry['build_returncode']=r.returncode;save();assert r.returncode==0
 entry['binary_sha256']=D(binary)
 for label,flags in [('original-ratio2',[]),('supplemental-ratio1',['+ratio=1']),('bad-delay',['+bad-response-delay'])]:
  image=out/(name+'-'+label+'.bin');shutil.copy2(m['initial_image_path'],image);cmd=[str(binary),'+spiflash0='+str(image)]+flags
  with (out/(name+'-'+label+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  text=(out/(name+'-'+label+'.log')).read_text();run={'name':label,'command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'-'+label+'.log')),'final_image_sha256':D(image)};entry['runs'].append(run);save()
  if label=='bad-delay':assert r.returncode!=0 and 'native XIP memory response differs from original controller' in text,text[-2000:]
  else:
   assert r.returncode==0,text[-2500:];match=re.search(r'^\{.*\}$',text,re.M);assert match
   run['coverage']=json.loads(match[0]);expected=next(z for z in next(c for c in original['cases'] if c['name']==name)['runs'] if z['name']==label)
   assert run['coverage']==expected['coverage'] and D(image)==expected['final_image_sha256']
   run['identical_complete_coverage_and_image_to_prior_epoch']=True
  save();print('Corrected source caller context full controller recovery',name,label,r.returncode,flush=True)
record.update(status='passed',all_invocations_finished=True);save()

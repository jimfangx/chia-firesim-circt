from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,re,resource,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
vsrc=root/'generators/testchipip/src/main/resources/testchipip/vsrc';csrc=root/'generators/testchipip/src/main/resources/testchipip/csrc';tool=root/'.conda-env/bin/verilator'
sources=[vsrc/n for n in ['SimSPIFlashModel.sv','SPIFlashMemCtrl.sv','plusarg_file_mem.sv']]+[csrc/n for n in ['plusarg_file_mem.cc','plusarg_file_mem.h']]
reference=root/'.local/config-matrix/spi-flash-originals-20261122/verification.json';original=json.loads(reference.read_text());assert original['status']=='source_reference_verified'
expected=original['targets'][0]['source_bound_resources'];assert all(D(p)==expected[p.name] for p in sources)
pins={str(p):D(p) for p in sources+[out/'FlashHostTop.sv',out/'source_flash.h',out/'test.cpp',Path(__file__),tool,root/'.conda-env/riscv-tools/include/fesvr/context.h',reference]}
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
record={'started_utc':datetime.now(timezone.utc).isoformat(),'input_sha256':pins,'verilator_version':subprocess.check_output([str(tool),'--version'],text=True).strip(),'cases':[],'all_invocations_finished':False,'scope':'Host-side original TestChipIP SimSPIFlashModel + SPIFlashMemCtrl + file-memory SV/DPI, no protocol rewrite and no posedge-only clock macro. Exact original large read-only256MiB and small writable1MiB parameters. Source protocol/file/state component validation only: no native whole Chipyard or PeekPoke timing/FPGA support claim yet.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for name,readonly,capacity,length in [('ro256m',1,268435456,4096),('rw1m',0,1048576,1048576)]:
 obj=out/('obj-'+name);assert not obj.exists();image=out/(name+'-image.bin');initial=out/(name+'-initial.bin');payload=bytes((i*73+11)&255 for i in range(length));initial.write_bytes(payload);image.write_bytes(payload)
 flags=f'-std=c++17 -I{csrc} -I{root}/.conda-env/riscv-tools/include -DSOURCE_FLASH_CAPACITY={capacity} -DSOURCE_FLASH_READONLY={readonly}'
 cmd=[str(tool),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','FlashHostTop','--Mdir',str(obj),f'-GREADONLY={readonly}',f'-GCAPACITY_BYTES={capacity}','-CFLAGS',flags,str(out/'FlashHostTop.sv')]+[str(p) for p in sources if p.suffix=='.sv']+[str(csrc/'plusarg_file_mem.cc'),str(out/'test.cpp')]
 step={'name':name,'readonly':bool(readonly),'capacity_bytes':capacity,'image_bytes':length,'build_command':cmd,'initial_image_path':str(initial),'initial_image_sha256':D(initial)};record['cases'].append(step);save()
 with (out/(name+'-build.log')).open('w') as log:p=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 step['build_returncode']=p.returncode;save();assert p.returncode==0,(out/(name+'-build.log')).read_text()[-3500:]
 exe=obj/'VFlashHostTop';step['test_binary_sha256']=D(exe);run=[str(exe),'+spiflash0='+str(image)]
 with (out/(name+'-run.log')).open('w') as log:p=subprocess.run(run,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 step.update(run_command=run,run_returncode=p.returncode,final_image_sha256=D(image));save();assert p.returncode==0,(out/(name+'-run.log')).read_text()[-3500:]
 coverage=re.search(r'^\{.*\}$',(out/(name+'-run.log')).read_text(),re.M);assert coverage;step['coverage']=json.loads(coverage[0]);step['negative_controls']=[]
 tests=[('missing-plusarg',None,[],'No memory image provided'),('drop-falling',payload,['+drop-falling'],'source flash protocol:'),('response-delay',payload,['+response-delay'],'source flash protocol:')]
 if not readonly:tests.append(('undersized-writable',payload[:4096],[],'not large enough'))
 for label,data,extra,message in tests:
  args=[str(exe)]
  if data is not None:
   bad_image=out/(name+'-'+label+'-image.bin');bad_image.write_bytes(data);args+=['+spiflash0='+str(bad_image)]
  args+=extra
  with (out/(name+'-'+label+'.log')).open('w') as log:r=subprocess.run(args,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  text=(out/(name+'-'+label+'.log')).read_text();assert r.returncode!=0 and message in text,(label,r.returncode,text[-2000:])
  step['negative_controls'].append({'name':label,'command':args,'returncode':r.returncode,'expected_diagnostic':message,'log_sha256':D(out/(name+'-'+label+'.log'))});save()
 print('Original SPI host source model verified',name,step['coverage'],flush=True)
record.update(all_invocations_finished=True,status='passed',finished_utc=datetime.now(timezone.utc).isoformat());save()

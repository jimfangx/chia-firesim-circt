from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,re,resource,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;source=root/'.local/config-matrix/spi-flash-host-source-20261122'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
assert load(out/'widget-build.json')['status']=='passed' and load(out/'core-emit.json')['returncode']==0 and load(out/'traces.json')['status']=='passed'
original=load(source/'verification.json');assert original['status']=='passed'
files=[out/'widget.sv',out/'native/post-fame-model-graph-boundary.sv',out/'TransportTop.sv',out/'transport.cpp',source/'source_flash.h',Path(__file__),out/'traces.json',out/'widget-build.json',out/'core-emit.json']
pins={str(p):D(p) for p in files};resource.setrlimit(resource.RLIMIT_CORE,(0,0))
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
record={'started_utc':datetime.now(timezone.utc).isoformat(),'input_sha256':pins,'cases':[],'all_invocations_finished':False,'scope':'Actual native FAME registered-pin fixture + complete native PeekPoke STEP queue/MMIO/AXI widget driving ORIGINAL flash source backend. Per-request source trace covers14commands. Test purpose: determine if current-cycle peek, host pin resolution, poke then step preserves every pin response and physical target edge under control-bus and output backpressure. This is transport validation, not an original Chipyard SPI controller replacement or full configuration pass.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for mode in original['cases']:
 name=mode['name'];obj=out/('obj-'+name);assert not obj.exists();old=source/('obj-'+name)
 extras=[old/n for n in ['VFlashHostTop__ALL.a','plusarg_file_mem.o','verilated_dpi.o']]
 for f in extras:pins[str(f)]=D(f)
 flags=f'-std=c++17 -I{source} -I{old}'
 cmd=[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','TransportTop','--Mdir',str(obj),'-CFLAGS',flags]+[str(f) for f in files[:4]]+list(map(str,extras))
 step={'name':name,'build_command':cmd};record['cases'].append(step);save()
 with (out/(name+'-build.log')).open('w') as log:b=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 step['build_returncode']=b.returncode;save();assert b.returncode==0,(out/(name+'-build.log')).read_text()[-4000:]
 binary=obj/'VTransportTop';step['binary_sha256']=D(binary);step['runs']=[]
 for label,extra in [('positive',[]),('bad-early-step',['+bad-early-step']),('bad-response-delay',['+bad-response-delay'])]:
  image=out/(name+'-'+label+'-image.bin');shutil.copy2(mode['initial_image_path'],image)
  trace=out/(name+'-pins.txt');cmd=[str(binary),'+spiflash0='+str(image),'+pins='+str(trace)]+extra
  with (out/(name+'-'+label+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  text=(out/(name+'-'+label+'.log')).read_text();entry={'name':label,'command':cmd,'returncode':r.returncode,'initial_image_sha256':D(mode['initial_image_path']),'final_image_sha256':D(image),'log_sha256':D(out/(name+'-'+label+'.log'))};step['runs'].append(entry);save()
  if label=='positive':
   assert r.returncode==0,text[-4000:];match=re.search(r'^\{.*\}$',text,re.M);assert match;step['coverage']=json.loads(match[0]);gold=next(c for c in load(out/'traces.json')['cases'] if c['name']==name);assert D(image)==gold['final_image_sha256'];step['persisted_image_matches_original_source_trace']=True
  else:assert r.returncode!=0 and 'SPI PeekPoke transport:' in text,(label,text[-3000:])
 print('Native MMIO + source-backed SPI exchange timing verified',name,step.get('coverage'),flush=True)
record.update(status='passed',all_invocations_finished=True,finished_utc=datetime.now(timezone.utc).isoformat());save()

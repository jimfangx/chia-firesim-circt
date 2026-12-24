from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,re,resource,shutil,subprocess

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
source=root/'.local/config-matrix/spi-flash-host-source-20261122'
installed=root/'automation/config_matrix/reference/spi_flash'
integration=root/'.local/config-matrix/spi-flash-host-integration-20261122'
sdk=root/'sims/firesim/sim/midas/src/main/cc'
load=lambda p:json.loads(Path(p).read_text())
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
emission=load(out/'emit-verification.json');assert emission['status']=='passed'
original=load(source/'verification.json');assert original['status']=='passed'
assert load(integration/'independent-verification.json')['status']=='passed'
env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
pins={str(p):digest(p) for p in [*installed.glob('*.h'), Path(__file__),out/'compare.cpp',out/'emit-verification.json',source/'verification.json',
       integration/'spi_flash_cycle_coordinator.h',integration/'spi_flash_host_runtime.h',integration/'source_flash.h',
       integration/'bridges/peek_poke.h',integration/'bridges/peek_poke.cc',sdk/'core/widget.cc',sdk/'core/timing.cc',
       root/'.local/config-matrix/spi-peekpoke-transport-20261122/widget.sv']}
record={'status':'running','input_sha256':pins,'cases':[],'started_utc':datetime.now(timezone.utc).isoformat(),
        'all_invocations_finished':False,'full_matrix_complete':False,
        'scope':'Unchanged original12module TLSPIFlash controllers from all three actual Chipyard SPI configurations, retaining their distinct10/13or12/15bit TileLink source IDs, actual native production normalization/FAME plus full PeekPoke AXI hardware, actual source flash backend factory and actual PeekPoke .cc. Independent raw-source direct controller evaluated at each physical native clock edge. Real TileLink register and XIP operations, all14flash commands, both clock edges, source image/readOnly/write/reset semantics, independent native token delays and invalid payloads. Ratio2 is original reference/peripheral clock relation; ratio1 is supplemental component clock-token coverage. This is extracted-controller integration, not whole-Rocket software or FPGA execution.'}
def save():
    assert all(digest(p)==h for p,h in pins.items())
    (out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save()
for name,mode in [('large-rom','ro256m'),('small-rw','rw1m'),('many-peripherals','ro256m')]:
    case=out/name;old=source/('obj-'+mode);model=next(c for c in original['cases'] if c['name']==mode)
    reference=case/'reference-obj';native=case/'native-obj'
    for f,h in next(c for c in emission['cases'] if c['name']==name)['products'].items():assert digest(f)==h;pins[f]=h
    for f in [old/'VFlashHostTop__ALL.a',old/'plusarg_file_mem.o',old/'verilated_dpi.o',Path(model['initial_image_path'])]:pins[str(f)]=digest(f)
    commands=[
      [str(root/'.conda-env/bin/verilator'),'--cc','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','Top','--prefix','VSourceController','--Mdir',str(reference),str(case/'reference.sv')],
      [str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','ControllerTop','--Mdir',str(native),
       '-CFLAGS',f'-std=c++17 -I{case} -I{installed} -I{reference} -I{integration} -I{old} -I{sdk} -DSOURCE_FLASH_CAPACITY={model["capacity_bytes"]} -DSOURCE_FLASH_READONLY={int(model["readonly"])}',
       '-LDFLAGS','-lgmp',str(case/'native.sv'),str(case/'ControllerTop.sv'),str(root/'.local/config-matrix/spi-peekpoke-transport-20261122/widget.sv'),
       str(out/'compare.cpp'),str(integration/'bridges/peek_poke.cc'),str(sdk/'core/widget.cc'),str(sdk/'core/timing.cc'),
       str(reference/'VSourceController__ALL.a'),str(old/'VFlashHostTop__ALL.a'),str(old/'plusarg_file_mem.o'),str(old/'verilated_dpi.o')]]
    step={'name':name,'source_mode':mode,'build_commands':commands,'builds':[],'runs':[]};record['cases'].append(step);save()
    for label,cmd in zip(['reference','native'],commands):
        with (case/(label+'-build.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
        step['builds'].append({'name':label,'returncode':r.returncode});save()
        if r.returncode:print((case/(label+'-build.log')).read_text()[-5000:],flush=True)
        assert r.returncode==0
    binary=native/'VControllerTop';step['binary_sha256']=digest(binary);save()
    for label,flags in [('original-ratio2',[]),('supplemental-ratio1',['+ratio=1']),('bad-delay',['+bad-response-delay'])]:
        image=case/(label+'-image.bin');shutil.copy2(model['initial_image_path'],image)
        cmd=[str(binary),'+spiflash0='+str(image)]+flags
        with (case/(label+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
        text=(case/(label+'.log')).read_text();run={'name':label,'command':cmd,'returncode':r.returncode,'log_sha256':digest(case/(label+'.log')),'final_image_sha256':digest(image)}
        step['runs'].append(run);save()
        if label!='bad-delay':
            assert r.returncode==0,text[-4000:]
            match=re.search(r'^\{.*\}$',text,re.M);assert match
            run['coverage']=json.loads(match[0]);assert run['coverage']['commands']==14
            expected=bytearray(Path(model['initial_image_path']).read_bytes())
            if not model['readonly']:
                for i in range(8,14):
                    a=0x400+(i-8)*0x20;expected[a:a+3]=bytes([0x39+i,0xc5-i,i*7])
            assert image.read_bytes()==expected,'actual controller final mmap image differs from exact independent expected bytes'
            run['persisted_image_verified']=True
        else:assert r.returncode!=0 and 'Original SPI controller:' in text,text[-4000:]
        save();print('Original source controller',name,label,r.returncode,run.get('coverage'),flush=True)
record.update(status='passed',all_invocations_finished=True,finished_utc=datetime.now(timezone.utc).isoformat());save()

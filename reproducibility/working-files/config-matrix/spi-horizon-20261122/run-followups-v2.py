from pathlib import Path
import json,subprocess,hashlib,shutil
p=Path(__file__).resolve().parent;root=p.parents[2]
base=json.loads((p/'after-result.json').read_text())['compile_command']
def execute(name,cmd,cwd=p):
 with (p/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=cwd,stdout=log,stderr=subprocess.STDOUT)
 print(name,r.returncode,flush=True)
 return {'name':name,'command':cmd,'returncode':r.returncode}
build=list(base);build[build.index(str(p/'horizon.cpp'))]=str(p/'horizon-fixed.cpp');build[-1]=str(p/'fixed')
record={'status':'running','steps':[],'scope':'Actual production coordinator and source model over real native FAME/PeekPoke AXI widget, cache/resume and production simulation_run scheduler/termination. Monitor-only clock shim; no original TLSPIFlash controller in this transport fixture.','full_matrix_complete':False}
def save():
 record['input_sha256']={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [p/'horizon-fixed.cpp',p/'driver.cpp',p/'run-followups-v2.py',root/'automation/config_matrix/reference/spi_flash/spi_flash_cycle_coordinator.h',root/'automation/config_matrix/reference/spi_flash/spi_flash_host_runtime.h',root/'automation/config_matrix/reference/spi_flash/source_flash.h',root/'automation/config_matrix/reference/spi_flash/firesim_top.cc']}
 (p/'followups-v2.json').write_text(json.dumps(record,indent=2)+'\n')
record['steps'].append(execute('fixed-build',build));save();assert record['steps'][-1]['returncode']==0
args=['+pins='+str(root/'.local/config-matrix/spi-peekpoke-transport-20261122/rw1m-pins.txt'),'+horizon=2315','+address=1048572','+expected=169','+settle']
for name,flags,want in [('resume',[],0),('poke-fault',['+bad-poke'],1)]:
 image=p/(name+'-image.bin');shutil.copy2(p/'before-image.bin',image)
 step=execute(name,[str(p/'fixed'),'+spiflash0='+str(image),*args,*flags]);record['steps'].append(step);save();assert step['returncode']==want
 if not want:assert image.read_bytes()==(p/'oracle-image.bin').read_bytes()
# Reuse generic SDK objects which do not depend on any target const header;
# their exact bytes are pinned here, rather than rebuilding unrelated bridges.
obj=root/'.local/config-matrix/spi-public-runtime-context-20261122/generated'
objects=[obj/'core'/n for n in ['widget.o','timing.o','simif.o','bridge_driver.o','stream_engine.o','widget_registry.o','simulation.o','systematic_scheduler.o','address_map.o']]
objects += [obj/'bridges'/n for n in ['clock.o','heartbeat.o','master.o','loadmem.o','fased_memory_timing_model.o']]
cmd=list(base[:base.index(str(p/'horizon.cpp'))]);cmd.remove('-DHAVE_SETTLE');cmd+=['-DFIRESIM_SOURCE_SPI_FLASH',str(p/'driver.cpp'),str(root/'automation/config_matrix/reference/spi_flash/firesim_top.cc'),str(root/'.local/config-matrix/spi-flash-host-integration-20261122/bridges/peek_poke.cc')]
cmd += [str(f) for f in objects]
cmd += base[base.index(str(root/'.local/config-matrix/spi-peekpoke-transport-20261122/obj-ro256m/VTransportTop__ALL.a')):]
cmd[-1]=str(p/'driver');record['steps'].append(execute('driver-build',cmd));record['reused_object_sha256']={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in objects};save();assert record['steps'][-1]['returncode']==0
for name,flags in [('final',['+max-cycles=2315']),('profile',['+max-cycles=2316','+test-profile','+profile-interval=2315']),('stop',['+max-cycles=5000','+test-stop']),('abort',['+max-cycles=5000','+test-abort'])]:
 d=p/name;d.mkdir(exist_ok=True);image=d/'image.bin';shutil.copy2(p/'before-image.bin',image)
 step=execute('driver-'+name,[str(p/'driver'),'+spiflash0='+str(image),args[0],*flags],cwd=d);record['steps'].append(step);save();assert step['returncode']==0
 if name!='abort':assert image.read_bytes()==(p/'oracle-image.bin').read_bytes()
# The exact previous production run loop must still reproduce both bugs.
oldcmd=list(cmd);i=oldcmd.index(str(root/'automation/config_matrix/reference/spi_flash/firesim_top.cc'));oldcmd[i]=str(p/'source-before/firesim_top.cc');oldcmd[-1]=str(p/'driver-before')
record['steps'].append(execute('driver-before-build',oldcmd));save();assert record['steps'][-1]['returncode']==0
for name,flags,error in [('final',['+max-cycles=2315'],'driver omitted final paused source write'),('profile',['+max-cycles=2316','+test-profile'],'profile saw uncommitted final source write')]:
 d=p/('before-'+name);d.mkdir(exist_ok=True);image=d/'image.bin';shutil.copy2(p/'before-image.bin',image)
 step=execute('driver-before-'+name,[str(p/'driver-before'),'+spiflash0='+str(image),args[0],*flags],cwd=d);record['steps'].append(step);save();assert step['returncode']==1
 assert error in (p/('driver-before-'+name+'.log')).read_text()
files=[root/'.local/config-matrix/spi-flash-host-integration-20261122/bridges/peek_poke.h',root/'.local/config-matrix/spi-flash-host-integration-20261122/config-rw1m/spi_flash_endpoints.h',p/'source-before/firesim_top.cc',p/'before-image.bin',p/'oracle-image.bin']
for step in record['steps']:
 for value in step['command']:
  f=Path(value)
  if f.is_absolute() and f.is_file() and value!=step['command'][-1]:files.append(f)
record['all_test_input_sha256']={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
record['log_sha256']={str(p/(step['name']+'.log')):hashlib.sha256((p/(step['name']+'.log')).read_bytes()).hexdigest() for step in record['steps']}
record['status']='passed';save()

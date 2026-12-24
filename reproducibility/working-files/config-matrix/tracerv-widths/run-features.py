from pathlib import Path
import fcntl,json,subprocess
r=Path.cwd();base=r/'.local/config-matrix';w=base/'tracerv-widths';output=base/'tracerv-native'
cmd=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(base/'catalog-ring/inventory.json'),'--compiler',str(r/'.local/goldengate-circt-tests/goldengate-circt'),'--output',str(output),'--target','chipyard.IbexConfig','--target','chipyard.LargeBoomAndRocketWithControlCoreConfig','--jobs','4','--java-heap','2G']
for p in ['u200','u250','u280','vcu118','f2','f1','corigin','v80']:cmd+=['--platform',p]
for axis,values in {'memory':['','FRFCFS16GBQuadRankLLC4MB'],'counter':['WithAutoCounter','WithAutoCounterPrintf'],'asserts':['WithSynthAsserts'],'prints':['WithPrintfSynthesis'],'ram':['WithMultiCycleRamModels'],'threading':['WithModelMultiThreading'],'ila':['WithAutoILA_ILADepth1024'],'nic_mode':['normal']}.items():
 for value in values:cmd+=['--axis',axis+'='+value]
(w/'features-command.json').write_text(json.dumps({'command':cmd,'planned_rows':64,'scope':'Existing named Ibex and mixed BOOM/Rocket/control-core targets; combined features preserve original target clocks/memory/peripherals. Counter flags are selected; actual nonempty counter bridges require separate evidence.'},indent=2)+'\n')
with (output/'matrix.lock').open('a') as f:
 print('Waiting for the active baseline writer lock.',flush=True);fcntl.flock(f,fcntl.LOCK_EX);fcntl.flock(f,fcntl.LOCK_UN)
print('Baseline writer finished; starting combined-feature selection.',flush=True)
with (w/'features.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
raise SystemExit(p.returncode)

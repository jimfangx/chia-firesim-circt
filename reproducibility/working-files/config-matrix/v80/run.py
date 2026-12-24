from pathlib import Path
import subprocess
root=Path.cwd();base=['python3','automation/config_matrix/matrix.py','run','--inventory','.local/config-matrix/catalog-ring/inventory.json','--compiler','.local/goldengate-circt-tests/goldengate-circt','--output','.local/config-matrix/v80-native','--baseline','--platform','v80','--axis','memory=','--axis','memory=FRFCFS16GBQuadRankLLC4MB','--jobs','2']
selections=[('baseline-corrected.log',['--target','chipyard.RocketConfig','--target','chipyard.TraceGenConfig']),('instrumented.log',['--target','firechip.chip.FireSimCIRCTInstrumentedRocketConfig','--axis','counter=WithAutoCounter','--axis','counter=WithAutoCounterPrintf','--axis','asserts=WithSynthAsserts','--axis','prints=WithPrintfSynthesis','--axis','ram=WithMultiCycleRamModels','--axis','threading=WithModelMultiThreading','--axis','ila=WithAutoILA_ILADepth1024'])]
for name,args in selections:
 with (root/'.local/config-matrix/v80'/name).open('w') as out:r=subprocess.run(base+args,stdout=out,stderr=subprocess.STDOUT)
 print(name,r.returncode,flush=True)
 if r.returncode:break

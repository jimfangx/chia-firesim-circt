from pathlib import Path
import json,os,sys,shutil
root=Path('/scratch/jfx/fsim-circt');sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/nitefury-streams/features-fixed';work.mkdir(exist_ok=True);source=root/'.local/config-matrix/nitefury-streams/features/input';input_receipt=json.loads((source/'result.json').read_text());assert input_receipt['returncode']==0
for name,digest in input_receipt['products'].items():assert matrix.digest(source/name)==digest,name
compiler=root/'.local/goldengate-circt-tests/goldengate-circt';pinned=work/('compiler-'+matrix.digest(compiler));shutil.copy2(compiler,pinned);runs=[]
for counter in ['WithAutoCounter','WithAutoCounterPrintf']:
 profile='_'.join([counter,'WithSynthAsserts','WithPrintfSynthesis','WithMultiCycleRamModels','WithModelMultiThreading','WithAutoILA','ILADepth2048','FCFS16GBQuadRankLLC4MB','BaseNitefuryConfig']);folder=work/counter;out=folder/'candidate';cmd=[str(pinned),str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(out),'--compile-baseline','--platform-config',profile]
 result=matrix.execute(cmd,folder,3600,dict(os.environ));result.update(profile=profile,compiler_sha256=matrix.digest(pinned),input_dir=str(source),configs=input_receipt['configs'],source_receipt_sha256=matrix.digest(source/'result.json'))
 if result['returncode']==0:
  products,error=matrix.complete_files(out,'nitefury');assert error is None,error;result['products']=products
 (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n');runs.append(result);print(counter,result['returncode'],result['stderr_tail'][-900:],flush=True)
(work/'compiles.json').write_text(json.dumps(runs,indent=2)+'\n');assert all(r['returncode']==0 for r in runs)

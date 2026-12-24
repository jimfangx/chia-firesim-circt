from pathlib import Path
import sys,json,os,shutil
root=Path('/scratch/jfx/fsim-circt');sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/nitefury-streams';compiler=root/'.local/goldengate-circt-tests/goldengate-circt';pinned=work/('compiler-'+matrix.digest(compiler))
if not pinned.exists():shutil.copy2(compiler,pinned)
inputs=json.loads((work/'nic-modifier-inputs.json').read_text());runs=[]
for row in inputs:
 for profile in ['BaseNitefuryConfig','FCFS16GBQuadRankLLC4MB_BaseNitefuryConfig']:
  folder=work/f'nic{row["count"]}'/profile;source=Path(row['input']);out=folder/'candidate';command=[str(pinned),str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(out),'--compile-baseline','--platform-config',profile,'--nic-mode=normal','--emit-debug-snapshots']
  r=matrix.execute(command,folder,3600,dict(os.environ));r.update(compiler_sha256=matrix.digest(pinned),source=row,profile=profile)
  if r['returncode']==0:
   products,error=matrix.complete_files(out,'nitefury');r.update(products=products,product_error=error);assert error is None,error
  (folder/'result.json').write_text(json.dumps(r,indent=2)+'\n');runs.append(r);print(row['count'],profile,r['returncode'],r['stderr_tail'][-700:],flush=True)
(work/'nic-compiles.json').write_text(json.dumps(runs,indent=2)+'\n');assert all(r['returncode']==0 for r in runs)

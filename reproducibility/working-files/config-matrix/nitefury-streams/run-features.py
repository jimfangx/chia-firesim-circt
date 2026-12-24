from pathlib import Path
import fcntl,json,os,sys,shutil
root=Path('/scratch/jfx/fsim-circt');sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
work=root/'.local/config-matrix/nitefury-streams/features';source=work/'input';source.mkdir(parents=True,exist_ok=True);m=json.loads((root/'.local/config-matrix/catalog-platform-scala/inventory.json').read_text());t=next(t for t in m['targets'] if t['name']=='chipyard.RocketConfig');configs=['firechip.chip.WithCIRCTFeatureChecks']+t['configs'];env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
command=[m['java'],'-Xmx4G','-cp',m['frontend'],'chipyard.Generator','--target-dir',str(source),'--name','FireSim','--top-module','firechip.chip.FireSim','--configs',','.join(configs)]
with (root/'.local/config-matrix/frontend.lock').open('w') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX);r=matrix.execute(command,source,900,env)
 if r['returncode']==0:
  products,resources=matrix.snapshot_blackboxes(source);products.update({name:matrix.digest(source/name) for name in ['FireSim.fir','FireSim.anno.json']});r.update(products=products,resources=resources)
r.update(configs=configs,frontend_sha256=m['frontend_sha256'],input_schema=3);(source/'result.json').write_text(json.dumps(r,indent=2)+'\n');assert r['returncode']==0,r
annotations=json.loads((source/'FireSim.anno.json').read_text());key=next(a['widgetConstructorKey'] for a in annotations if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel');assert key['axi4Edge']['address']==[{'base':2147483648,'mask':268435455}]
compiler=root/'.local/goldengate-circt-tests/goldengate-circt';pinned=work/('compiler-'+matrix.digest(compiler));shutil.copy2(compiler,pinned);runs=[]
for counter in ['WithAutoCounter','WithAutoCounterPrintf']:
 profile='_'.join([counter,'WithSynthesizedAsserts','WithSynthesizedPrints','WithMultiCycleRamModels','WithModelMultiThreading','WithAutoILA','FCFS16GBQuadRankLLC4MB','BaseNitefuryConfig']);folder=work/counter;out=folder/'candidate';cmd=[str(pinned),str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(out),'--compile-baseline','--platform-config',profile]
 result=matrix.execute(cmd,folder,3600,env);result.update(profile=profile,compiler_sha256=matrix.digest(pinned),input_dir=str(source),configs=configs)
 if result['returncode']==0:
  products,error=matrix.complete_files(out,'nitefury');assert error is None,error;result['products']=products
 (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n');runs.append(result);print(counter,result['returncode'],result['stderr_tail'][-900:],flush=True)
(work/'verification-pending.json').write_text(json.dumps(runs,indent=2)+'\n');assert all(r['returncode']==0 for r in runs)

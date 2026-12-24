from pathlib import Path
import json,hashlib,subprocess,datetime,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-groundtest';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());image=build['binary_sha256'][str(r/'.local/goldengate-circt-tests/goldengate-circt')];binary=w/('compiler-'+image);assert sha(binary)==image;old=r/'.local/config-matrix/cva6-blackbox/compiler-41c52bf9526903fb6597a8b6e703d91c0c6351196df759871f29a60a1db6006c';inventory=r/'.local/config-matrix/trace-visibility-inventory-v2-20261120/inventory.json';m=json.loads(inventory.read_text());sys.path.insert(0,str(r/'automation/config_matrix'));import matrix;cases=[]
for target,platform,profile in [('chipyard.BoomV3TraceGenConfig','f2','BaseF2Config'),('chipyard.BoomV4TraceGenConfig','u250','FRFCFS16GBQuadRankLLC4MB_BaseXilinxAlveoU250Config')]:
 t=next(t for t in m['targets'] if t['name']==target);key=matrix.input_identity(m,t);source=r/'.local/config-matrix/vitis-groundtest-matrix-20261120/inputs'/key;inp=json.loads((source/'result.json').read_text());assert inp['status']=='elaborated'
 directories=[];runs=[]
 for mode,compiler in [('current',binary),('reference',old)]:
  d=w/('cpu-'+target.split('.')[-1]+'-'+mode);cmd=[str(compiler),str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(d),'--compile-baseline','--platform-config',profile,'--output-filename-base','FireSim-generated'];h=sha(compiler)
  reused=target=='chipyard.BoomV3TraceGenConfig' and (d/'FireSim-generated.sv').exists()
  if reused:
   products,error=matrix.complete_files(d,platform);assert not error,error
   code=0
  else:
   with (w/(d.name+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
   code=p.returncode
  assert not code,(w/(d.name+'.log')).read_text()[-2500:];assert sha(compiler)==h;directories.append(d);runs.append({'command':cmd,'returncode':code,'compiler_sha256':h,'reused_previously_observed_successful_run':reused});print('CPU GroundTest',target,mode,code,'reused' if reused else 'executed',flush=True)
 a,error=matrix.complete_files(directories[0],platform);assert not error,error;z,error=matrix.complete_files(directories[1],platform);assert not error,error;assert a.keys()==z.keys();same=[];pathonly=[]
 for name,h in a.items():
  if h==z[name]:same.append(name);continue
  assert name.endswith(('.f','.json')),name;assert (directories[0]/name).read_text().replace(str(directories[0]),'<OUTPUT>')==(directories[1]/name).read_text().replace(str(directories[1]),'<OUTPUT>'),name;pathonly.append(name)
 ann=json.loads((directories[0]/'post-fame-xdc-all.json').read_text());assert sum(x.get('widgetClass')=='firechip.goldengateimplementations.GroundTestBridgeModule' for x in ann)==1
 cases.append({'target':target,'platform':platform,'runs':runs,'byte_identical_products':same,'path_only_products':pathonly,'current_products':a,'reference_products':z});print('CPU GroundTest products',len(same),'identical',len(pathonly),'path-only',flush=True)
(w/'cpu-groundtest-verification.json').write_text(json.dumps({'passed':True,'compiler_sha256':image,'cases':cases,'case_count':2,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')

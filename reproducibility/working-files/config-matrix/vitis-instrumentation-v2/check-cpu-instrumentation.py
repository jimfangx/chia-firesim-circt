from pathlib import Path
import json,hashlib,shutil,os,subprocess,datetime,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-instrumentation-v2';m=json.loads((r/'.local/config-matrix/current-source-inventory-20261120/baseline-inventory.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
target=next(t for t in m['targets'] if t['name']=='firechip.chip.FireSimCIRCTInstrumentedRocketConfig');key=matrix.input_identity(m,target);source=r/'.local/config-matrix/vitis-instrumentation-v2-matrix-20261120/inputs'/key;receipt=json.loads((source/'result.json').read_text());assert receipt['status']=='elaborated'
compiler=json.loads((w/'matrix-start.json').read_text())['commands'][0];compiler=Path(compiler[compiler.index('--compiler')+1]);old=r/'.local/config-matrix/cva6-blackbox/compiler-41c52bf9526903fb6597a8b6e703d91c0c6351196df759871f29a60a1db6006c';runs=[]
for mode,image in [('current',compiler),('reference',old)]:
 out=w/('cpu-instrumentation-'+mode);dest=out/'inputs'/key
 if not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(source,dest,copy_function=os.link)
 for p,h in receipt['products'].items():assert sha(dest/p)==h
 cmd=['python3',str(r/'automation/config_matrix/matrix.py'),'run','--inventory',str(r/'.local/config-matrix/current-source-inventory-20261120/baseline-inventory.json'),'--compiler',str(image),'--output',str(out),'--target',target['name'],'--platform','u250','--baseline','--jobs','1','--axis','counter=WithAutoCounter','--axis','asserts=WithSynthAsserts','--axis','memory=FRFCFS16GBQuadRankLLC4MB','--compile-timeout','7200'];h=sha(image)
 with (w/('cpu-instrumentation-'+mode+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 runs.append({'command':cmd,'returncode':p.returncode,'compiler_sha256':h,'compiler_preserved':sha(image)==h});(w/'cpu-instrumentation-runs.json').write_text(json.dumps(runs,indent=2)+'\n');print('CPU actual CSV/assertion regression',mode,p.returncode,flush=True)
 assert not p.returncode
rows=[]
for mode in ['current','reference']:
 found=list((w/('cpu-instrumentation-'+mode)/'rows').glob('*/result.json'));assert len(found)==1;row=json.loads(found[0].read_text());assert row['status']=='compiled';rows.append((row,found[0].parent/'candidate'))
a,ap=rows[0];z,zp=rows[1];assert a['products'].keys()==z['products'].keys();same=[];pathonly=[]
for name,h in a['products'].items():
 if h==z['products'][name]:same.append(name);continue
 assert name.endswith(('.f','.json')),name;assert (ap/name).read_text().replace(str(ap),'<OUTPUT>')==(zp/name).read_text().replace(str(zp),'<OUTPUT>'),name;pathonly.append(name)
ann=json.loads((ap/'post-fame-xdc-all.json').read_text());counts={k:sum(x.get('widgetClass')=='midas.widgets.'+k+'BridgeModule' for x in ann) for k in ['Assert','AutoCounter']};assert all(counts.values()),counts
proof={'passed':True,'scope':'Complete U250 FRFCFS+LLC with actual CSV and assertion bridges; unchanged CPU-managed production products against established compiler41c52.','current_compiler_sha256':a['compiler_sha256'],'reference_compiler_sha256':z['compiler_sha256'],'byte_identical_products':same,'path_only_products':pathonly,'actual_instrumentation_counts':counts,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'cpu-instrumentation-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('CPU actual CSV/assertion products:',len(same),'identical',len(pathonly),'path-only',flush=True)

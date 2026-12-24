from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';meta=json.loads((w/'host-test.json').read_text());rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for label,mode in [('multi-fased-host-source-rtl',0),('multi-fased-host-postwidth-source-rtl',2)]:
 report=json.loads((root/'.local/goldengate-circt-tests'/label/'verification.json').read_text())
 for case in report['cases']:
  count,base=case['count'],case['base'];name=f'count{count}-base{base}';out=w/'final-source-reproduction'/label/name;out.mkdir(parents=True,exist_ok=True);cmd=[meta['path'],str(out/'native.mlir'),str(count),str(base),str(mode)]
  with (out/'check.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
  matched={}
  for name in ['native.mlir','native.mlir.sv','native.mlir.sv.origins.json']:
   p=out/name;q=root/'.local/goldengate-circt-tests'/label/out.name/name;assert sha(p)==sha(q),(label,name);matched[name]=sha(p)
  rows.append({'count':count,'base':base,'post_width':mode==2,'producer_sha256':report['native_test_sha256'],'comparison_cycles':case['comparison_cycles'],'simulation_cycles':case['simulation_cycles'],'command':cmd,'byte_identical_artifacts':matched});print('reproduced',label,count,flush=True)
(w/'source-rtl-reproduction-final.json').write_text(json.dumps({'passed':True,'final_builder_sha256':meta['sha256'],'cases':rows,'comparison_cycles':sum(r['comparison_cycles'] for r in rows),'simulation_cycles':sum(r['simulation_cycles'] for r in rows),'additional_cycles_credited':0,'scope':'The final audit builder exactly reproduces the tested MLIR, production RTL and origin metadata for all six original-source comparisons. The all-source attachment milestone retains the exact earlier host-transport helpers and production RTL. This binds only those six transport cuts; new crossbar behavior has separate comparisons.'},indent=2)+'\n')

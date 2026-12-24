from pathlib import Path
import json, sys, shutil, concurrent.futures, os
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'automation/config_matrix'))
import matrix
work=ROOT/'.local/config-matrix/corigine/full-memory-regression'
compiler=ROOT/'.local/goldengate-circt-tests/goldengate-circt'
sha=matrix.digest(compiler)
work.mkdir(parents=True,exist_ok=True)
pinned=work/('goldengate-circt-'+sha)
if not pinned.exists():shutil.copy2(compiler,pinned)
assert matrix.digest(pinned)==sha
selected=[]
for p in (ROOT/'.local/config-matrix/ddr-address-platforms/rows').glob('*/result.json'):
 r=json.loads(p.read_text())
 if r['status']=='compiled' and r['target']=='firechip.chip.FireSimCIRCTInstrumentedRocketConfig' and r['platform'] in ['u250','f2'] and not r['settings']['memory']:
  selected.append((p,r))
assert len(selected)==2,len(selected)
env=dict(os.environ);env['PATH']=str(ROOT/'.conda-env/bin')+':'+str(ROOT/'.conda-env/riscv-tools/bin')+':'+env['PATH']
def check(item):
 old_receipt,old=item
 directory=work/old['platform'];candidate=directory/'candidate'
 command=list(old['command']);command[0]=str(pinned);command[command.index('--output-dir')+1]=str(candidate)
 result=matrix.execute(command,directory,900,env)
 if result['returncode']!=0:raise RuntimeError(str(result))
 products,error=matrix.complete_files(candidate,old['platform']);assert not error,error
 identical=[];normalized=[]
 for name,h in old['products'].items():
  if name=='firrtl_black_box_resource_files.f':
   a=(old_receipt.parent/'candidate'/name).read_text().replace(str(old_receipt.parent/'candidate'),'CANDIDATE')
   b=(candidate/name).read_text().replace(str(candidate),'CANDIDATE');assert a==b;normalized.append(name)
  else:assert products[name]==h,(old['platform'],name);identical.append(name)
 result.update(old_receipt=str(old_receipt),compiler_sha256=sha,products=products,byte_identical=identical,path_normalized=normalized)
 matrix.write_json(directory/'result.json',result)
 return {'platform':old['platform'],'byte_identical_products':len(identical),'path_normalized_products':normalized,'receipt':str(directory/'result.json')}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(check,selected))
matrix.write_json(work/'comparison.json',{'compiler_sha256':sha,'rows':results,'note':'Exact frozen stock 16GiB input replay; these older-frontend regressions do not add current-frontend coverage.'})
print(json.dumps(results))

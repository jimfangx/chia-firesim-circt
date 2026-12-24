from pathlib import Path
import json,hashlib,subprocess,concurrent.futures,time,os,shutil
root=Path.cwd();base=root/'.local/config-matrix';out=base/'tracerv-disabled/regressions';out.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
compiler=root/'.local/goldengate-circt-tests/goldengate-circt';current=sha(compiler);pinned=out/('goldengate-circt-'+current)
if not pinned.exists():shutil.copy2(compiler,pinned)
assert sha(pinned)==current
reference='d90fd63488d822ad209ac96ab38aa7b2052a4d4939da347a75869533f18d90d3';sources=[]
for name in ['tracerv-native','tracerv-instrumented','f1-native','vcu118-platform-regression']:
 for p in (base/name/'rows').glob('*/result.json'):
  j=json.loads(p.read_text())
  if j['status']=='compiled' and j['compiler_sha256']==reference:sources.append((p,j))
assert len(sources)==214,len(sources)
(out/'plan.json').write_text(json.dumps({'compiler_sha256':current,'reference_compiler_sha256':reference,'planned_rows':len(sources),'reference_receipts':[str(p) for p,j in sources]},indent=2)+'\n')
def run(item):
 p,j=item;d=out/p.parent.parent.parent.name/j['row_id'];d.mkdir(parents=True,exist_ok=True);receipt=d/'result.json'
 if receipt.exists():return json.loads(receipt.read_text())
 for f,h in j['inputs'].items():assert sha(Path(j['input_dir'])/f)==h
 old=p.parent/'candidate';candidate=d/'candidate';candidate.mkdir(exist_ok=True);cmd=list(j['command']);cmd[0]=str(pinned);cmd[cmd.index('--output-dir')+1]=str(candidate)
 start=time.monotonic();env=os.environ.copy();env['PATH']=str(root/'.conda-env/bin')+':'+str(root/'.conda-env/riscv-tools/bin')+':'+env['PATH']
 with (d/'compile.log').open('w') as log:
  try:proc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=900);code=proc.returncode
  except subprocess.TimeoutExpired:code=124
 differences=[];products={};identical=relocated=0
 if code==0:
  for f,h in j['products'].items():
   assert sha(old/f)==h
   n=candidate/f
   if not n.exists():differences.append(f+':missing');continue
   products[f]=sha(n)
   if products[f]==h:identical+=1;continue
   if f=='firrtl_black_box_resource_files.f':
    a=(old/f).read_text();b=n.read_text()
    if a.replace(str(old),'CANDIDATE')==b.replace(str(candidate),'CANDIDATE') and all(sha(Path(x))==sha(Path(y)) for x,y in zip(a.splitlines(),b.splitlines())):relocated+=1;continue
   differences.append(f)
 result={'status':'verified' if code==0 and not differences else 'failed','returncode':code,'target':j['target'],'platform':j['platform'],'profile':j['profile'],'settings':j['settings'],'compiler_sha256':current,'reference_receipt':str(p),'reference_receipt_sha256':sha(p),'reference_compiler_sha256':reference,'command':cmd,'seconds':round(time.monotonic()-start,3),'input_dir':j['input_dir'],'inputs':j['inputs'],'products':products,'byte_identical_products':identical,'equivalent_resource_manifest_relocations':relocated,'differences':differences}
 receipt.write_text(json.dumps(result,indent=2)+'\n');print(result['status'],j['target'],j['platform'],j['profile'],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,sources))
summary={'compiler_sha256':current,'planned_rows':len(sources),'verified_rows':sum(x['status']=='verified' for x in rows),'failed_rows':sum(x['status']!='verified' for x in rows),'byte_identical_products':sum(x['byte_identical_products'] for x in rows),'equivalent_resource_manifest_relocations':sum(x['equivalent_resource_manifest_relocations'] for x in rows),'rows':rows}
(out/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print({k:v for k,v in summary.items() if k!='rows'},flush=True)
raise SystemExit(bool(summary['failed_rows']))

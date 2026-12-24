from pathlib import Path
import concurrent.futures,datetime,json,os,sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'cva6-blackbox';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=json.loads((work/'compiler.json').read_text());assert matrix.digest(Path(compiler['path']))==compiler['sha256']
jobs=[p for kind in ['regressions','progress'] for p in (base/'multi-fased-ddr-mmio/validated'/kind).glob('*/result.json')];assert len(jobs)==22

def run(ref):
 old=json.loads(ref.read_text());out=work/'catalogue-regressions'/ref.parent.name;candidate=out/'candidate';cmd=list(old['command']);cmd[0]=compiler['path'];cmd[cmd.index('--output-dir')+1]=str(candidate);cmd=[x for x in cmd if not x.startswith('--debug-snapshot-filter=')]
 for n,h in old['inputs'].items():assert matrix.digest(Path(old['source_receipt']).parent/n)==h
 result=matrix.execute(cmd,out,7200,dict(os.environ));result.update(name=old['name'],reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref),compiler_sha256=compiler['sha256'],inputs=old['inputs'])
 if result['returncode']==0:
  result['products'],error=matrix.complete_files(candidate,old['platform']);assert not error,error
  same=[];pathOnly=[]
  for n,h in old['products'].items():
   assert matrix.digest(ref.parent/'candidate'/n)==h
   if result['products'].get(n)==h:same.append(n)
   else:
    assert n=='firrtl_black_box_resource_files.f',(old['name'],n)
    assert (candidate/n).read_text().replace(str(candidate),'OUTPUT')==(ref.parent/'candidate'/n).read_text().replace(str(ref.parent/'candidate'),'OUTPUT')
    pathOnly.append(n)
  result.update(byte_identical_products=same,path_only_products=pathOnly)
 matrix.write_json(out/'result.json',result);print(old['name'],result['returncode'],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
record=dict(passed=all(r['returncode']==0 for r in rows),compiler_sha256=compiler['sha256'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),complete_compiles=len(rows),byte_identical_products=sum(len(r.get('byte_identical_products',[])) for r in rows),path_only_resource_lists=sum(len(r.get('path_only_products',[])) for r in rows),rows=rows)
matrix.write_json(work/'catalogue-regression-verification.json',record);assert record['passed']

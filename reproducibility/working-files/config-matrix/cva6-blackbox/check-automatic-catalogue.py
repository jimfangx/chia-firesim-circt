from pathlib import Path
import concurrent.futures,datetime,json,os,re,sys
root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=json.loads((work/'compiler.json').read_text());build=json.loads((work/'build-status.json').read_text());assert build['returncode']==0 and 'include/goldengate/KnownExternalModuleDependencies.h' in build['source_sha256'];assert matrix.digest(Path(compiler['path']))==compiler['sha256']
references=[('generic-corigine',work/'typed-native/result.json','corigin'),('dmi-corigine',work/'variants/chipyard.dmiCVA6Config-corigin/result.json','corigin'),('generic-f2-frfcfs-llc-csv',work/'variants/chipyard.CVA6Config-f2/result.json','f2'),('generic-u250-fcfs-printf',work/'variants/chipyard.CVA6Config-u250/result.json','u250'),('stock-f2',work/'stock/f2-native/result.json','f2')]

def positive(job):
 name,ref,platform=job;previous=json.loads(ref.read_text());assert previous['returncode']==0;cmd=list(previous['command']);idx=cmd.index('--blackbox-contracts');del cmd[idx:idx+2];cmd[0]=compiler['path'];out=work/'automatic'/name;old=Path(cmd[cmd.index('--output-dir')+1]);candidate=out/'candidate';cmd[cmd.index('--output-dir')+1]=str(candidate)
 result=matrix.execute(cmd,out,7200,dict(os.environ));result.update(name=name,compiler_sha256=compiler['sha256'],reference_receipt=str(ref),reference_receipt_sha256=matrix.digest(ref),platform=platform)
 if result['returncode']==0:
  result['products'],error=matrix.complete_files(candidate,platform);assert not error,error
  expected,error=matrix.complete_files(old,platform);assert not error,error;same=[];paths=[]
  for n,h in expected.items():
   if result['products'].get(n)==h:same.append(n)
   else:
    assert n=='firrtl_black_box_resource_files.f',(name,n)
    assert (candidate/n).read_text().replace(str(candidate),'OUTPUT')==(old/n).read_text().replace(str(old),'OUTPUT');paths.append(n)
  result.update(byte_identical_products=same,path_only_resource_lists=paths)
 matrix.write_json(out/'result.json',result);print(name,result['returncode'],result['stderr_tail'][-1000:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(positive,references))
assert all(r['returncode']==0 for r in rows)
# Deliberately stale source/signature cases must retain conservative blackbox
# analysis. Copy resource bytes; never mutate shared source-cache hardlinks.
base=json.loads((work/'typed-native/result.json').read_text());original=list(base['command']);idx=original.index('--blackbox-contracts');del original[idx:idx+2]
sourceFir=Path(original[1]);sourceAnno=Path(original[original.index('--annotation-file')+1]);raw=json.loads(sourceAnno.read_text());sources=set()
def visit(value):
 if isinstance(value,dict):
  if value.get('class')=='firrtl.transforms.BlackBoxPathAnno' and value.get('path','').endswith('CVA6CoreBlackbox.preprocessed.sv'):sources.add(value['path'])
  for v in value.values():visit(v)
 elif isinstance(value,list):
  for v in value:visit(v)
visit(raw);assert len(sources)==1;resource=sources.pop();negatives=[]
for kind in ['source-hash','parameter-signature']:
 out=work/'automatic-rejections'/kind;out.mkdir(parents=True,exist_ok=True);fir=sourceFir.read_text();anno=sourceAnno.read_text()
 if kind=='source-hash':
  altered=out/'CVA6CoreBlackbox.preprocessed.sv';altered.write_bytes(Path(resource).read_bytes()+b'\n// deliberate catalogue source mismatch\n');assert resource in fir and resource in anno;fir=fir.replace(resource,str(altered));anno=anno.replace(resource,str(altered))
 else:
  fir,count=re.subn(r'(?m)^    parameter BHT_ENTRIES = 16$','    parameter BHT_ENTRIES = 32',fir);assert count==1,count
 (out/'FireSim.fir').write_text(fir);(out/'FireSim.anno.json').write_text(anno)
 cmd=list(original);cmd[0]=compiler['path'];cmd[1]=str(out/'FireSim.fir');cmd[cmd.index('--annotation-file')+1]=str(out/'FireSim.anno.json');cmd[cmd.index('--output-dir')+1]=str(out/'candidate')
 result=matrix.execute(cmd,out,7200,dict(os.environ));result.update(kind=kind,compiler_sha256=compiler['sha256'])
 assert result['returncode']!=0 and 'unresolved combinational dependencies' in result['stderr_tail'] and 'CVA6CoreBlackbox' in result['stderr_tail'],result
 assert not (out/'candidate/FireSim-generated.sv').exists()
 matrix.write_json(out/'result.json',result);negatives.append(result);print('conservative rejection',kind,flush=True)
record=dict(passed=True,compiler=compiler,complete_cva6_compiles=len(rows),source_signature_rejections=len(negatives),byte_identical_products=sum(len(r['byte_identical_products']) for r in rows),path_only_resource_lists=sum(len(r['path_only_resource_lists']) for r in rows),rows=rows,negatives=negatives,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
matrix.write_json(work/'automatic-catalogue-verification.json',record)

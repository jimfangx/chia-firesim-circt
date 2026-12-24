from pathlib import Path
import datetime,fcntl,json,os,shutil,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-widget-headers';sys.path.insert(0,str(r/'automation/config_matrix'));import matrix,report
read=lambda p:json.loads(Path(p).read_text());manifest_path=r/'.local/config-matrix/multi-tsi/catalog/inventory.json';manifest=read(manifest_path);targets={t['name']:t for t in manifest['targets'] if t['eligibility']!='excluded'};compiler=r/'.local/config-matrix/cva6-blackbox/compiler-41c52bf9526903fb6597a8b6e703d91c0c6351196df759871f29a60a1db6006c';digest=matrix.digest(compiler);assert digest=='41c52bf9526903fb6597a8b6e703d91c0c6351196df759871f29a60a1db6006c';jobs=[]
for label,oldname,newname in [('named','baseline-corigine-cva6-current','baseline-corigine-cva6-resumed-20261120'),('other-platform','baseline-other-platforms-cva6-current','baseline-other-platforms-cva6-resumed-20261120')]:
 old=r/'.local/config-matrix'/oldname;dest=r/'.local/config-matrix'/newname;assert not dest.exists(),dest
 with (old/'matrix.lock').open('r') as lock:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(lock,fcntl.LOCK_UN)
 inputs=[];rows=[];dest.mkdir()
 for target in targets.values():
  key=matrix.input_identity(manifest,target);source=old/'inputs'/key;receipt=source/'result.json'
  if not receipt.exists():continue
  d=read(receipt);assert d['target']==target['name'] and d['configs']==target['configs'] and d['input_schema']==matrix.INPUT_SCHEMA
  output=dest/'inputs'/key;output.mkdir(parents=True)
  for name,h in d['products'].items():
   p=source/name;assert p.resolve().is_relative_to(source.resolve()) and matrix.digest(p)==h
   q=output/name;q.parent.mkdir(parents=True,exist_ok=True);os.link(p,q)
  for name in ['result.json','stdout.log','stderr.log']:
   if (source/name).is_file():shutil.copy2(source/name,output/name)
  inputs.append(dict(source_receipt=str(receipt),source_receipt_sha256=matrix.digest(receipt),destination=str(output),products=d['products']))
 for receipt in sorted((old/'rows').glob('*/result.json')):
  row=read(receipt);assert row['compiler_sha256']==digest;target=targets[row['target']];status,reason=report.assess(dict(row,_receipt=str(receipt)),target,manifest);assert status==row['status'] and reason is None,(receipt,status,reason)
  output=dest/'rows'/receipt.parent.name;output.mkdir(parents=True);shutil.copy2(receipt,output/'result.json')
  if status=='compiled':
   # Completed original candidates remain immutable. In-flight old candidates
   # are never linked, copied, removed or reused by this continuation.
   (output/'candidate').symlink_to((receipt.parent/'candidate').resolve(),target_is_directory=True)
   products,error=matrix.complete_files(output/'candidate',row['platform']);assert not error and products==row['products'],(receipt,error)
  rows.append(dict(source_receipt=str(receipt),source_receipt_sha256=matrix.digest(receipt),status=status,destination_receipt=str(output/'result.json'),candidate_reused=status=='compiled'))
 command=read(r/'.local/config-matrix/cva6-blackbox'/(label+'-survey-command.json'));command[command.index('--output')+1]=str(dest);assert command[command.index('--compiler')+1]==str(compiler)
 proof=dict(scope='Continuation of the exact same promoted compiler/frontend/inventory in a new output directory after the old process handle disappeared and its OS matrix lock was released. Only fully verified completed receipts are reused; original inputs/candidates remain immutable. Incomplete old candidates are isolated. Reused rows are not new coverage cells.',inventory=str(manifest_path),inventory_sha256=matrix.digest(manifest_path),compiler_sha256=digest,old_output=str(old),output=str(dest),source_receipts=inputs,completed_rows=rows,command=command,prepared_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());path=w/('resume-'+label+'.json');path.write_text(json.dumps(proof,indent=2)+'\n');jobs.append(dict(label=label,proof=str(path),reused_inputs=len(inputs),reused_completed_rows=len(rows),output=str(dest)))
(w/'resumed-surveys.json').write_text(json.dumps(jobs,indent=2)+'\n');print(jobs,flush=True)

from pathlib import Path
import datetime,hashlib,json,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';reference=r/'.local/config-matrix/fpga-managed-control';old=json.loads((reference/'source-reference.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cmd=old['command'].copy();cmd=[x for x in cmd if not x.startswith('--debug-snapshot-filter=')];cmd+=['--debug-snapshot-filter=post-fame-host-memory-platform','--debug-snapshot-filter=post-fame-fpga-top'];out=w/'legacy-reference';out.mkdir(exist_ok=True);cmd[cmd.index('--output-dir')+1]=str(out);binary=Path(cmd[0]);digest=sha(binary);assert digest==old['compiler_sha256'];input_paths=[Path(cmd[1]),Path(cmd[cmd.index('--annotation-file')+1])];inputs={str(p):sha(p) for p in input_paths}
(w/'legacy-reference-start.json').write_text(json.dumps(dict(command=cmd,compiler_sha256=digest,input_sha256=inputs,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
with (w/'legacy-reference.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'legacy-reference.log').read_text()[-2000:];assert sha(binary)==digest
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
original,error=matrix.complete_files(reference/'source-reference','u250');assert not error,error;current,error=matrix.complete_files(out,'u250');assert not error,error
identical=[];path_only=[]
for name,value in original.items():
 if current[name]==value:identical.append(name);continue
 assert name.endswith(('.f','.json')),name
 assert (reference/'source-reference'/name).read_text().replace(str(reference/'source-reference'),'<OUTPUT>')==(out/name).read_text().replace(str(out),'<OUTPUT>'),name
 path_only.append(name)
assert original.keys()==current.keys();late=out/'post-fame-fpga-top.mlir';assert late.is_file()
proof=dict(passed=True,scope='Unchanged promoted compiler rerun of the exact original instrumented Rocket U250+Print input with a later debug snapshot, after actual host memory and platform shell assembly. Complete final products preserve the original frozen run.',command=cmd,returncode=p.returncode,compiler_sha256=digest,input_sha256=inputs,late_ir=str(late),late_ir_sha256=sha(late),byte_identical_products=identical,path_only_products=path_only,products=current,producer_sha256=sha(Path(__file__)),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'legacy-reference.json').write_text(json.dumps(proof,indent=2)+'\n');print('Frozen compiler reference',len(identical),'identical',len(path_only),'path-only; late IR',sha(late),flush=True)

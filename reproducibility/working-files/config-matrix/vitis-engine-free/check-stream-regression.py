from pathlib import Path
import json,hashlib,subprocess,datetime,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-engine-free';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build'];native=w/('compiler-'+build['binary_sha256'][str(r/'.local/goldengate-circt-tests/goldengate-circt')]);h=sha(native);assert h==build['binary_sha256'][str(r/'.local/goldengate-circt-tests/goldengate-circt')];sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
cases=[]
for mode,root,target in [('aes','vitis-instrumentation-v2-focus-matrix-20261120','chipyard.AES256ECBRocketConfig'),('csv-assertions','vitis-instrumentation-v2-matrix-20261120','firechip.chip.FireSimCIRCTInstrumentedRocketConfig')]:
 rows=[]
 for p in (r/'.local/config-matrix'/root/'rows').glob('*/result.json'):
  row=json.loads(p.read_text())
  if row['status']=='compiled' and row['target']==target and not row['settings']['memory'] and (mode!='aes' or not any(v for k,v in row['settings'].items() if k!='nic_mode')):rows.append((row,p))
 assert len(rows)==1;row,receipt=rows[0];cmd=row['command'].copy();cmd[0]=str(native);old=Path(cmd[cmd.index('--output-dir')+1]);directory=w/('stream-regression-'+mode);cmd[cmd.index('--output-dir')+1]=str(directory)
 with (w/('stream-regression-'+mode+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert not p.returncode,(w/('stream-regression-'+mode+'.log')).read_text()[-3000:]
 a,error=matrix.complete_files(directory,'vitis');assert not error,error;z,error=matrix.complete_files(old,'vitis');assert not error,error;assert a.keys()==z.keys();same=[];pathonly=[]
 for name,digest in a.items():
  if digest==z[name]:same.append(name);continue
  assert name.endswith(('.f','.json')),name;assert (directory/name).read_text().replace(str(directory),'<OUTPUT>')==(old/name).read_text().replace(str(old),'<OUTPUT>'),name;pathonly.append(name)
 assert (directory/'FireSim-generated.env.tcl').read_bytes()==(old/'FireSim-generated.env.tcl').read_bytes()
 cases.append({'case':mode,'command':cmd,'returncode':p.returncode,'reference_receipt':str(receipt),'reference_receipt_sha256':sha(receipt),'reference_compiler_sha256':row['compiler_sha256'],'byte_identical_products':same,'path_only_products':pathonly,'current_products':a,'reference_products':z});print('Existing stream graph',mode,len(same),'identical',len(pathonly),'path-only',flush=True)
assert sha(native)==h;(w/'stream-regression-verification.json').write_text(json.dumps({'passed':True,'compiler_sha256':h,'cases':cases,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')

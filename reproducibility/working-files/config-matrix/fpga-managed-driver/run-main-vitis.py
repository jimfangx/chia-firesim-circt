from pathlib import Path
import hashlib,json,shutil,subprocess,datetime,os,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';build=json.loads((w/'cmake-build.json').read_text());assert not build['returncode'] and build['unchanged_during_build'];sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p,h in build['source_sha256'].items():assert sha(p)==h,p
binary=r/'.local/goldengate-circt-tests/goldengate-circt';digest=sha(binary);pinned=w/('compiler-'+digest)
if not pinned.exists():shutil.copy2(binary,pinned)
assert sha(pinned)==digest
old=None
for p in (r/'.local/config-matrix/current-source-baseline-20261120/rows').glob('*/result.json'):
 row=json.loads(p.read_text())
 if row.get('platform')=='vitis' and row.get('target')=='chipyard.AES256ECBRocketConfig':old=row;break
assert old is not None
for name,h in old['inputs'].items():assert sha(Path(old['input_dir'])/name)==h,name
out=w/'main-vitis-aes';out.mkdir(exist_ok=True);cmd=old['command'].copy();cmd[0]=str(pinned);cmd[cmd.index('--output-dir')+1]=str(out)
proof={'command':cmd,'compiler_sha256':digest,'frontend_sha256':old['frontend_sha256'],'target':old['target'],'platform':'vitis','settings':old['settings'],'input_dir':old['input_dir'],'inputs':old['inputs'],'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(w/'main-vitis-start.json').write_text(json.dumps(proof,indent=2)+'\n');env=dict(os.environ);env['RISCV']=str(r/'.conda-env/riscv-tools');env['PATH']=str(r/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
with (w/'main-vitis.stdout.log').open('w') as stdout,(w/'main-vitis.stderr.log').open('w') as stderr:p=subprocess.run(cmd,stdout=stdout,stderr=stderr,env=env)
proof.update(returncode=p.returncode,compiler_preserved=sha(pinned)==digest,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
products,error=matrix.complete_files(out,'vitis');proof.update(products=products,output_error=error)
(w/'main-vitis-run.json').write_text(json.dumps(proof,indent=2)+'\n');print('Main Vitis AES',p.returncode,'products',len(products),'output error',error,flush=True)
print((w/'main-vitis.stderr.log').read_text()[-5000:],flush=True)
assert not p.returncode and not error and proof['compiler_preserved']

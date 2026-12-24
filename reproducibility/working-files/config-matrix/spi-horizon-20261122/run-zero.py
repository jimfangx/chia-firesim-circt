from pathlib import Path
import json,hashlib,subprocess,shutil,resource
p=Path(__file__).resolve().parent
D=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
parent=json.loads((p/'followups-v2.json').read_text());assert parent['status']=='passed'
cmd=list(next(s['command'] for s in parent['steps'] if s['name']=='driver-build'));cmd[cmd.index(str(p/'driver.cpp'))]=str(p/'driver-zero.cpp');cmd[-1]=str(p/'driver-zero')
record={'status':'running','steps':[],'input_sha256':{str(f):D(f) for f in [p/'driver-zero.cpp',p/'run-zero.py',p/'followups-v2.json',p/'before-image.bin']},'scope':'Actual production SPI simulation_run at max-cycles=0: source image initialization must execute, but no post-bootstrap target edge or image mutation; original missing/undersized writable image errors remain fatal.','full_matrix_complete':False}
def run(name,cmd,cwd):
 with (p/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=cwd,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':cmd,'returncode':r.returncode,'log_sha256':D(p/(name+'.log'))});(p/'zero-result.json').write_text(json.dumps(record,indent=2)+'\n');print(name,r.returncode,flush=True);return r.returncode
assert run('zero-build',cmd,p)==0
trace=next(v for s in parent['steps'] for v in s['command'] if v.startswith('+pins='))
for name in ['valid','missing','undersized']:
 d=p/('zero-'+name);d.mkdir(exist_ok=True);image=d/'image.bin'
 if name=='undersized':image.write_bytes(bytes(4096))
 else:shutil.copy2(p/'before-image.bin',image)
 args=[str(p/'driver-zero'),trace,'+max-cycles=0']
 if name!='missing':args.append('+spiflash0='+str(image))
 rc=run('zero-'+name,args,d);text=(p/('zero-'+name+'.log')).read_text()
 if name=='valid':assert rc==0;assert image.read_bytes()==(p/'before-image.bin').read_bytes()
 elif name=='missing':assert rc!=0 and 'No memory image provided' in text
 else:assert rc!=0 and 'not large enough' in text
record['status']='passed';(p/'zero-result.json').write_text(json.dumps(record,indent=2)+'\n')

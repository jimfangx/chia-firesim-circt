from pathlib import Path
import json,subprocess,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
compiler=json.loads((root/'.local/config-matrix/blackbox-path-resources-v2-20261122/compiler.json').read_text())
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert D(compiler['path'])==compiler['sha256']
result=out/'matrix';assert not result.exists()
cmd=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(out/'inventory.json'),'--compiler',compiler['path'],'--output',str(result),'--target','chipyard.GCDHLSRocketConfig','--platform','f2','--baseline','--jobs','1','--java-heap','8G','--elaboration-timeout','604800','--compile-timeout','604800']
record={'command':cmd,'compiler':compiler,'input_sha256':{str(p):D(p) for p in [Path(__file__),out/'inventory.json',out/'environment.json']},'all_invocations_finished':False,'scope':'Fresh canonical HLS-enabled matrix elaboration through unchanged original Scala make constructor and actual vendor tool. No cached paired elaboration seeded. Native baseline F2 and actual SDK required.','full_matrix_complete':False}
(out/'matrix-launch.json').write_text(json.dumps(record,indent=2)+'\n')
with (out/'matrix.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['native_returncode']=r.returncode
if r.returncode==0:
 sdk=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(result),'--output',str(result/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
 with (out/'matrix-sdk.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record.update(sdk_command=sdk,sdk_returncode=s.returncode)
record['all_invocations_finished']=True
assert all(D(p)==h for p,h in record['input_sha256'].items())
(out/'matrix-terminal.json').write_text(json.dumps(record,indent=2)+'\n');print('Fresh canonical HLS matrix terminal',record.get('native_returncode'),record.get('sdk_returncode'),flush=True)
raise SystemExit(record.get('native_returncode') or record.get('sdk_returncode',1))

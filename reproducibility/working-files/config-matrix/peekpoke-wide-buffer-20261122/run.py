from pathlib import Path
import json,subprocess,sys,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));from source_backend_sdk import copy_sdk
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
copy_sdk(out/'sdk');canonical=root/'sims/firesim/sim/midas/src/main/cc'
pins={str(p):D(p) for p in [Path(__file__),out/'test.cpp',root/'automation/config_matrix/source_backend_sdk.py',out/'sdk-overlay.json',canonical/'bridges/peek_poke.cc',canonical/'bridges/peek_poke.h',out/'sdk/bridges/peek_poke.cc',out/'sdk/bridges/peek_poke.h']}
record={'status':'running','input_sha256':pins,'cases':[],'scope':'Original PeekPoke multiword-poke allocation leak reproduced; isolated SDK uses matching GMP deallocator. Actual driver/custom allocation hooks and MMIO word roundtrips, padding and truncation tested. Canonical SDK unchanged.','full_matrix_complete':False}
def save():
 assert all(D(f)==h for f,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
for name,sdk,want in [('before',canonical,1),('after',out/'sdk',0)]:
 cmd=[str(root/'.conda-env/bin/x86_64-conda-linux-gnu-c++'),'-std=c++17','-O2','-I'+str(sdk),str(out/'test.cpp'),str(sdk/'bridges/peek_poke.cc'),str(sdk/'core/widget.cc'),str(sdk/'core/timing.cc'),'-lgmp','-o',str(out/name)]
 with (out/(name+'-build.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0
 with (out/(name+'.log')).open('w') as log:r=subprocess.run([str(out/name)],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record['cases'].append({'name':name,'compile_command':cmd,'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});save();assert r.returncode==want
 if name=='before':assert 'multiword poke leaked' in (out/(name+'.log')).read_text()
 print('Wide PeekPoke',name,r.returncode,flush=True)
record['status']='passed';save()

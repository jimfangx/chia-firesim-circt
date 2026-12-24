from pathlib import Path
import hashlib,json,os,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
vsrc=root/'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v';csrc=root/'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc';scala=root/'generators/rocket-chip/src/main/scala/rocket/DebugROB.scala'
files=[Path(__file__),out/'prepare.py',out/'DebugROBHostTop.sv',out/'test.cpp',vsrc,csrc,scala]
pins={str(f):D(f) for f in files};record={'status':'running','input_sha256':pins,'steps':[],'scope':'Original unmodified DebugROBPushTrace/PushWb/PopTrace RTL and debug_rob.cc C++ queues, literal Verilated host component. Exact phase/reset/unbounded/state/512-bit contracts required by future FireSim adapter. No new Chipyard native compilation, SDK or host bridge claim.','full_matrix_complete':False}
def save():
 assert all(D(f)==h for f,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
def run(name,cmd):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':list(map(str,cmd)),'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});save();print(name,r.returncode,flush=True);return r.returncode
save();env=dict(os.environ);env['PATH']=str(root/'.conda-env/bin')+':'+env.get('PATH','')
obj=out/'obj';cmd=[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--no-timing','-Wno-fatal','-j','2','--top-module','DebugROBHostTop','--Mdir',str(obj),'-CFLAGS','-std=c++17 -O2',str(out/'DebugROBHostTop.sv'),str(vsrc),str(csrc),str(out/'test.cpp')]
assert run('build',cmd)==0
binary=obj/'VDebugROBHostTop';record['binary_sha256']=D(binary)
for name,args in [('original',[]),('missing-pop-negedge',['+drop-falling']),('truncated-writeback',['+truncate-wdata'])]:
 rc=run(name,[str(binary),*args]);text=(out/(name+'.log')).read_text()
 if name=='original':assert rc==0,text[-2000:];record['coverage']=json.loads(next(s for s in text.splitlines() if s.startswith('{')))
 else:assert rc==1 and 'DebugROB source contract:' in text
record.update(status='passed',all_invocations_finished=True);save()

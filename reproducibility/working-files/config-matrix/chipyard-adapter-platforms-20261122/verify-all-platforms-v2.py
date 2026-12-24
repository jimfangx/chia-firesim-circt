from pathlib import Path
from collections import Counter
import hashlib,json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'))
from verify_blackboxes import audit
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
summary=json.loads((out/'summary-all-platforms.json').read_text())
sdk=json.loads((out/'sdk-all-platforms.json').read_text())
launch=json.loads((out/'launch-results.json').read_text())
assert launch['all_invocations_finished']
assert summary['planned_rows']==summary['attempted_rows']==40
assert summary['counts']=={'compiled':39,'compile_failed':1}
assert sdk['verified_rows']==39 and not sdk['selection_complete']
rows=[(p,json.loads(p.read_text())) for p in out.glob('rows/*/result.json')]
assert len(rows)==40
expected={(t,p) for t in summary['targets'] for p in summary['platforms']}
assert {(r['target'],r['platform']) for _,r in rows}==expected
inputs={str(p):D(p) for p in [out/'summary-all-platforms.json',out/'sdk-all-platforms.json',out/'launch-results.json',Path(__file__),root/'automation/config_matrix/verify_blackboxes.py']}
audits=[];guard=[]
for p,r in rows:
 inputs[str(p)]=D(p)
 if r['status']=='compile_failed':
  assert (r['target'],r['platform'])==('chipyard.LLCChipletConfig','nitefury')
  assert r['returncode']==1 and not r['timeout']
  assert 'LoadMem allocation exceeds physical host memory capacity' in r['stderr_tail']
  a=root/'generators/chipyard/src/main/scala/config/ChipletConfigs.scala'
  b=root/'sims/firesim/sim/midas/src/main/scala/midas/Config.scala'
  assert 'new freechips.rocketchip.subsystem.WithExtMemSize((1 << 30) * 4L)' in a.read_text().split('class LLCChipletConfig',1)[1].split('class MultiSim',1)[0]
  assert 'size      = 0x40000000L' in b.read_text().split('class NitefuryConfig',1)[1].split('class ',1)[0]
  inputs.update({str(f):D(f) for f in [a,b]})
  guard.append({'target':r['target'],'platform':r['platform'],'target_memory_bytes':4<<30,'physical_host_memory_bytes':1<<30,'native_failure_retained':True})
  continue
 runtime=out/'sdk'/r['row_id']/'result.json'
 check=json.loads(runtime.read_text())
 assert check['returncode']==0
 assert all(D(f)==h for f,h in check['input_sha256'].items())
 inputs[str(runtime)]=D(runtime)
 source=Path(r['input_dir'])
 check=audit(source/'FireSim.fir',source/'FireSim.anno.json',p.parent/'candidate')
 assert check['status']=='passed',check['errors']
 audits.append({'row_id':r['row_id'],'target':r['target'],'platform':r['platform'],'required_files':check['required_files'],'input_sha256':check['input_sha256']})
 print(r['target'],r['platform'],'SDK+source RTL closure checked',flush=True)
fidelity=root/'.local/config-matrix/chipyard-adapter-fidelity-v3-20261122/verification.json'
assert json.loads(fidelity.read_text())['status']=='passed'
inputs[str(fidelity)]=D(fidelity)
assert all(D(f)==h for f,h in inputs.items())
result={'status':'completed_with_platform_capacity_rejection','attempted_cells':40,'verified_compile_sdk_and_resource_cells':39,'platform_rejections':guard,'platforms':summary['platforms'],'targets':summary['targets'],'compiler_sha256':summary['compiler_sha256'],'frontend_sha256':sdk['frontend_epochs'][0],'input_sha256':inputs,'resource_audits':audits,'scope':'Four original standalone targets on all ten supported platforms.39 native compilations, actual SDK checks and source RTL closure audits. One original4GiB LLC-chiplet/1GiB Nitefury physical capacity rejection retained as failed native row; source target memory not shrunk. Source hardware fidelity proof is separate. Other option axes and full matrix remain incomplete.','full_matrix_complete':False}
(out/'verification-all-platforms-v2.json').write_text(json.dumps(result,indent=2)+'\n')
print('39 native+SDK+resource cells verified; one exact source capacity rejection retained',flush=True)

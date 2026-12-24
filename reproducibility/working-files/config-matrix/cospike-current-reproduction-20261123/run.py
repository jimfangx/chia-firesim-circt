from pathlib import Path
import collections,hashlib,json,subprocess,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
parentpath=base/'current-source-remaining-baseline-20261120/rows/17de65378e2bb55076cdf58ae6813220c56c82f124ba03552d41ce051e12be67/result.json';parent=load(parentpath)
assert parent['target']=='firechip.chip.FireSimLargeBoomCospikeConfig' and parent['platform']=='f2'
source=Path(parent['input_dir']);source_receipt=load(source/'result.json');assert source_receipt['status']=='elaborated'
compilerpath=base/'fame-completion-batch-20261123/compiler.json';compiler=load(compilerpath);assert digest(compiler['path'])==compiler['sha256']
pins={str(p):digest(p) for p in [Path(__file__),parentpath,source/'result.json',compilerpath,Path(compiler['path'])]}
for name,h in parent['inputs'].items():assert digest(source/name)==h;pins[str(source/name)]=h
annotations=load(source/'FireSim.anno.json');cospikes=[a for a in annotations if a.get('widgetClass')=='firechip.goldengateimplementations.CospikeBridgeModule'];assert len(cospikes)==1
candidate=out/'candidate';command=[compiler['path'],str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(candidate),'--compile-baseline','--platform-config','BaseF2Config','--nic-mode=normal','--output-filename-base','FireSim-generated']
record=dict(status='running_current_compiler_original_Cospike_reproduction',compiler=compiler,input_sha256=pins,target=parent['target'],original_Cospike_widths=cospikes[0]['widgetConstructorKey']['widths'],original_channel_count=len(cospikes[0]['bridgeChannels']),command=command,scope='Exact original elaborated FireSimLargeBoomCospike target and complete channel/constructor input bytes from older failed baseline, replayed on frozen3c7. No currentfrontend equivalence, source edits, bridge replacement, native/SDK/resource/RTL/runtime/fullmatrix pass inferred.',full_matrix_complete=False)
p=out/'verification.json';p.write_text(json.dumps(record,indent=2)+'\n');start=time.monotonic()
with (out/'native.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
log=(out/'native.log').read_text();record.update(status='native_terminal_requires_Cospike_support_audit',returncode=r.returncode,seconds=time.monotonic()-start,error_lines=[line for line in log.splitlines() if 'goldengate-circt:' in line or 'error:' in line][-12:]);p.write_text(json.dumps(record,indent=2)+'\n');print(record['status'],r.returncode,record['error_lines'],flush=True)

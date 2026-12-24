from pathlib import Path
import hashlib,json,re,shutil,sys
root=Path('/scratch/jfx/fsim-circt');out=root/'.local/config-matrix/gcd-hls-busy-observer-20261122';out.mkdir(exist_ok=True);dest=out/'input';assert not dest.exists()
source=root/'.local/config-matrix/gcd-hls-toolchain-20261122/firesim-harness';shutil.copytree(source,dest)
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
original=(dest/'FireSim.fir').read_text();annotations=json.loads((dest/'FireSim.anno.json').read_text());assert not any(a.get('label')=='configmatrix_hls_busy_cycles' for a in annotations)
header=re.search(r'(?m)^  module ClockSinkDomain_1[^\n]*:\s*[^\n]*',original);assert header
end=re.search(r'(?m)^  (?:module|extmodule)\s',original[header.end():]);body=original[header.start():header.end()+end.start() if end else len(original)]
for expected in ['output clock : Clock','output reset : Reset','output io : { gcd_busy : UInt<1>}','connect io.gcd_busy,']:
 assert expected in body,expected
prefix='~FireSim|ClockSinkDomain_1>'
event={'class':'midas.InternalAutoCounterFirrtlAnnotation','target':prefix+'io.gcd_busy','clock':prefix+'clock','reset':prefix+'reset','label':'configmatrix_hls_busy_cycles','description':'Original HLS peripheral busy-high target cycles, excluding its own reset; not completed requests','opType':{'class':'midas.targetutils.PerfCounterOps$Accumulate$'},'coverGenerated':False}
after=annotations+[event]
m=re.search(r'(?m)^circuit[^\n]*:\s*%\[',original)
updated=original
if m:
 start=m.end()
 while original[start].isspace():start+=1
 embedded,end=json.JSONDecoder().raw_decode(original,start);assert embedded==annotations and original[end:end+1]==']';updated=original[:start]+json.dumps(after,indent=2)+original[end:]
module_start=re.search(r'(?m)^  (?:module|extmodule)\s',original).start();new_start=re.search(r'(?m)^  (?:module|extmodule)\s',updated).start();assert original[module_start:]==updated[new_start:]
(dest/'FireSim.fir').write_text(updated)
for n in ['FireSim.anno.json','FireSim.frontend.anno.json']:
 if (dest/n).exists():(dest/n).write_text(json.dumps(after,indent=2)+'\n')
sys.path.insert(0,str(root/'automation/config_matrix'));from hardware_fidelity import compare
fidelity=compare(source/'FireSim.fir',dest/'FireSim.fir','ChipTop');assert fidelity['status']=='passed' and fidelity['identical_reachable_definitions']==935
receipt={'status':'passed','event':event,'module_definitions_byte_identical':True,'module_definitions_sha256':hashlib.sha256(original[module_start:].encode()).hexdigest(),'original_input_sha256':{str(source/n):D(source/n) for n in ['FireSim.fir','FireSim.anno.json']},'input_sha256':{str(p):D(p) for p in dest.rglob('*') if p.is_file()},'source_fidelity':fidelity,'scope':'Metadata-only observation of the original peripheral busy signal in its original clock/reset domain. Original target935definitions and HLS vendor RTL retained. Counts busy-high cycles; no claim about requests, software traffic or completed hardware simulation. Actual feature activation and compiler support pending.','full_matrix_complete':False}
(out/'source-observer.json').write_text(json.dumps(receipt,indent=2)+'\n');shutil.copy2(Path(__file__),out/'prepare.py');print('Original HLS busy observer prepared',fidelity['identical_reachable_definitions'])

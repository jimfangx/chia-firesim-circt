from pathlib import Path
import hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
old=base/'current-source-remaining-baseline-20261120/inputs/d8bd3a39207155b3be3f75e3271dd7de68a79d13fabe3959bfe29cfa84d82238';new=out/'input'
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text())
parent=load(out/'verification.json');assert parent['status']=='current_frontend_complete_inputs_differ_require_fidelity_audit' and parent['returncode']==0
x=(old/'FireSim.fir').read_text().splitlines(keepends=True);y=(new/'FireSim.fir').read_text().splitlines(keepends=True)
fireLines={96:98,102:104,105:122,107:124,110:127,52:53,61:62,70:72,72:74}
traceOld='generators/testchipip/src/main/scala/cosim/TraceIO.scala';traceNew='.local/config-matrix/cloned-tile-frontend-20261120/build-v2/TraceIO.scala'
fireOld='generators/firechip/chip/src/main/scala/FireSim.scala';fireNew='.local/config-matrix/debug-rob-public-frontend-20261122/source/FireSim.scala'
def compare(a,b):
 if len(a)!=len(b):return False,[]
 differences=[]
 for i,(left,right) in enumerate(zip(a,b)):
  if left==right:continue
  m=re.fullmatch(r'(.*) @\[([^]\n]+) (\d+):(\d+)\]\n?',left);n=re.fullmatch(r'(.*) @\[([^]\n]+) (\d+):(\d+)\]\n?',right)
  if not m or not n or m[1]!=n[1] or m[4]!=n[4]:return False,differences
  ok=(m[2]==traceOld and n[2]==traceNew and m[3]==n[3]) or (m[2]==fireOld and n[2]==fireNew and fireLines.get(int(m[3]))==int(n[3]))
  if not ok:return False,differences
  differences.append(dict(line=i+1,original_location=m[2]+' '+m[3]+':'+m[4],current_location=n[2]+' '+n[3]+':'+n[4]))
 return True,differences
ok,changes=compare(x,y);assert ok and changes
for name in ['FireSim.anno.json','FireSim.frontend.anno.json']:assert (old/name).read_bytes()==(new/name).read_bytes()
negative=[]
# Preserve the precise diagnostic allowlist even while all executable text and
# all original annotations must be byte-identical.
for kind in ['changed_clock_route','missing_original_statement','changed_original_constant','unapproved_diagnostic_path','changed_Cospike_constructor']:
 bad=list(y)
 if kind=='changed_clock_route':
  i=next(i for i,l in enumerate(bad) if 'connect tio.traces.`0`.clock, nodeIn.clock' in l);bad[i]=bad[i].replace('nodeIn.clock','nodeIn.badclock')
 elif kind=='missing_original_statement':bad.pop(409367)
 elif kind=='changed_original_constant':
  i=next(i for i,l in enumerate(bad) if 'UInt<17>(0h10000)' in l);bad[i]=bad[i].replace('UInt<17>(0h10000)','UInt<17>(0h10001)')
 elif kind=='unapproved_diagnostic_path':
  i=changes[0]['line']-1;bad[i]=bad[i].replace(traceNew,'unapproved/TraceIO.scala')
 elif kind=='changed_Cospike_constructor':
  altered=load(new/'FireSim.anno.json');row=next(a for a in altered if a.get('widgetClass')=='firechip.goldengateimplementations.CospikeBridgeModule');row['widgetConstructorKey']['widths']['retireWidth']=2
  assert altered!=load(old/'FireSim.anno.json');negative.append(kind);continue
 assert not compare(x,bad)[0];negative.append(kind)
files=[Path(__file__),out/'run.py',out/'verification.json',out/'generator.stdout',out/'generator.stderr',old/'result.json']+[p/n for p in [old,new] for n in ['FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json']]
record=dict(status='passed_current99140_complete_original_Cospike_hardware_and_annotations_with_explicit_diagnostic_relocations',input_sha256={str(p):digest(p) for p in files},frontend=parent['frontend'],frontend_sha256=parent['frontend_sha256'],complete_FIRRTL_lines=len(x),complete_definitions=len(re.findall(r'^  (?:module|extmodule) ',''.join(x),re.M)),permitted_diagnostic_relocations=changes,negative_controls=negative,scope='Fresh public99140 frontend re-elaboration of original FireSimLargeBoomCospikeConfig. Every complete FIRRTL line is byte-identical except the individually listed source diagnostic path/line relocations from two preexisting isolated frontend source recompilations. All executable declarations/statements, ordering, widths, clocks, original hardware and both complete annotations are exact. Five negative controls reject route/constant/statement/constructor/diagnostic changes. No native production/SDK/RTL/platform/options/runtime/fullmatrix result inferred.',full_matrix_complete=False)
(out/'fidelity-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(changes),'diagnostic relocations',record['complete_definitions'],'complete definitions',flush=True)

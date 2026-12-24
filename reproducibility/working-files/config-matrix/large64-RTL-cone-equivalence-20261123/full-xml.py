from pathlib import Path
import json,hashlib,subprocess,time,gzip,shutil
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=out/'full-xml-verification.json';assert not p.exists();record=dict(status='running_actual_old_new_complete_RTL_XML_elaboration',cases=[],full_matrix_complete=False,scope='Read-only analysis inputs for hierarchical common-output/state transition comparison. Exact complete olda9 and new3c7 original64core F2 publishedRTL; no hardware edits, missing-module stubs or reduced matrix cells. XML elaboration alone does not establish equivalence.')
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
for name,source in [('old',base/'cloned-v4-index-native-20261122/native-f2'),('new',base/'fame-completion-batch-20261123/large64/f2/candidate')]:
 xml=out/(name+'-full.xml');assert not xml.exists();primitive=root/'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
 cmd=[str(root/'.conda-env/bin/verilator'),'--xml-only','--xml-output',str(xml),'--top-module','FPGATop','--timing','-DSYNTHESIS','-Wno-fatal','-I'+str(source),str(source/'FireSim-generated.sv'),str(primitive)]
 case=dict(name=name,status='running',command=cmd,input_sha256={str(x):D(x) for x in [Path(__file__),source/'FireSim-generated.sv',primitive]});record['cases'].append(case);save();start=time.monotonic()
 with (out/(name+'-full.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 case.update(returncode=r.returncode,seconds=time.monotonic()-start);save();assert r.returncode==0
 case.update(status='passed_complete_XML_elaboration',xml_sha256=D(xml),xml_bytes=xml.stat().st_size);save();print(name,'complete XML0',case['xml_bytes'],flush=True)
record['status']='passed_both_complete_original64core_RTL_XML_elaborations_not_equivalence';save()

from pathlib import Path
import gzip,hashlib,json,shutil
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-host';dest=root/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/MultiFASEDHost'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
old=json.loads((dest/'provenance.json').read_text());shutil.copy2(dest/'provenance.json',w/'initial-reference-provenance.json');oldcases={r['count']:r for r in old['oracles']}
sc=json.loads((w/'reference-scalac.json').read_text());rows=json.loads((w/'reference-generations.json').read_text());assert sc['returncode']==0 and len(rows)==6;oracles=[]
for r in rows:
 assert r['returncode']==r['lowering_returncode']==0
 count=r['count'];suffix='-postwidth' if r['post_width'] else '';p=w/'reference'/f'count{count}{suffix}'/'source.sv';out=dest/f'count{count}{suffix}.sv.gz'
 if not r['post_width']:assert sha(p)==oldcases[count]['uncompressed_sha256'],'base reference changed'
 out.write_bytes(gzip.compress(p.read_bytes(),mtime=0));oracles.append({'count':count,'base':32 if count in [2,8] else 16,'post_width':r['post_width'],'file':out.name,'sha256':sha(out),'uncompressed_sha256':sha(p)})
cp=sc['command'][sc['command'].index('-classpath')+1];deps={p:sha(p) for p in cp.split(':') if Path(p).is_file()}
record={'oracles':oracles,'source_sha256':sc['source_sha256'],'dependency_sha256':deps,'source_scope':'Complete original AXI4Deinterleaver.scala, AXI4 Buffer.scala and AXI4AddressTranslation.scala are recompiled with the parameter/clock wrapper. Unchanged Chisel, diplomacy and other dependencies use the recorded existing jars. Isolated Scala build, not a full SBT assembly. Four base and two post-width-conversion cuts all carry 64-bit AXI data. Source arbitration and physical ID indexing are outside these cuts.','initial_four_references_reproduced_exactly':True}
(dest/'provenance.json').write_text(json.dumps(record,indent=2)+'\n');print('Six references frozen; initial four reproduced byte for byte.')

from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-egress';native=json.loads((w/'native-test.json').read_text());original=root/'.local/goldengate-circt-tests/multi-fased-egress-source-rtl/verification.json';rtl=json.loads(original.read_text());assert rtl['passed'] and rtl['native_rtl_emitter'];rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for case in rtl['cases']:
 c,b=case['count'],case['base'];out=w/'source-rtl-reproduced'/f'count{c}-base{b}';out.mkdir(parents=True,exist_ok=True);cmd=[native['path'],str(out/'native.mlir'),str(c),str(b)]
 with (out/'command.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
 old=Path(case['commands'][0][1]).parent;matches={}
 for name in ['native.mlir','native.sv']:
  assert sha(out/name)==sha(old/name),(c,b,name);matches[name]=sha(out/name)
 original_origins=json.loads((old/'native.sv.origins.json').read_text());now=json.loads((out/'native.sv.origins.json').read_text());assert now==original_origins
 rows.append({'count':c,'base':b,'exact_artifact_sha256':matches,'original_directory':str(old),'reproduced_directory':str(out),'original_memory_origins_sha256':sha(old/'native.sv.origins.json'),'reproduced_memory_origins_sha256':sha(out/'native.sv.origins.json'),'command':cmd});print(c,b,'identical MLIR, production RTL and origins',flush=True)
record={'passed':True,'original_verification':str(original),'original_verification_sha256':sha(original),'original_builder_sha256':rtl['native_test_sha256'],'final_builder_sha256':native['sha256'],'scope':'Final builder reproduces the exact MLIR, production RTL and memory-origin metadata used for all four original source RTL cases. No extra source cycles are counted.','cases':rows,'comparison_cycles_bound_to_final_builder':rtl['comparison_cycles']};(w/'source-rtl-reproduction.json').write_text(json.dumps(record,indent=2)+'\n')

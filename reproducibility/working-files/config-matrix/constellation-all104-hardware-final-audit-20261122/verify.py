from pathlib import Path
import json,hashlib
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;cache={};load=lambda p:json.loads(Path(p).read_text())
def D(path):
 p=str(Path(path).resolve())
 if p not in cache:
  h=hashlib.sha256()
  with open(p,'rb') as f:
   for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
  cache[p]=h.hexdigest()
 return cache[p]
def pins(d):
 for p,h in d.get('input_sha256',{}).items():assert D(p)==h,p
nativeproof=base/'constellation-all1040-final-audit-v2-20261122/verification.json';native=load(nativeproof);assert native['status']=='passed_independent_all1040_native_SDK_source_resources_audit';sources={}
for r in native['rows']:sources.setdefault(r['target'],set()).add(r['input_dir'])
assert len(sources)==104 and all(len(x)==1 for x in sources.values());sources={n:Path(next(iter(v))) for n,v in sources.items()};proofpaths=[Path(__file__),nativeproof];seen=set();rows=[]
for dirname,expected in [('constellation-all104-target-fidelity-20261122',52),('constellation-remaining51-target-fidelity-20261122',29),('constellation-remaining21-target-fidelity-20261122',21)]:
 p=base/dirname/'verification.json';record=load(p);assert len(record['targets'])==expected;pins(record);proofpaths.append(p)
 for r in record['targets']:
  target=r['target'];assert target in sources and target not in seen;seen.add(target);f=Path(r['verification']);j=load(f);assert j['status']=='passed_all_reachable_original_target_definitions_unchanged' and j['target']==target and D(f)==r['verification_sha256'];pins(j);assert j['input_sha256'][str(sources[target]/'FireSim.fir')]==D(sources[target]/'FireSim.fir') and j['input_sha256'][str(sources[target]/'FireSim.anno.json')]==D(sources[target]/'FireSim.anno.json');assert len(j['module_sha256'])==j['identical_reachable_definitions'];rows.append({'target':target,'comparison':'exact_all_original_reachable_definitions_after_source_locations_only','identical_reachable_definitions':j['identical_reachable_definitions'],'proof':str(f),'proof_sha256':D(f)})
assert len(rows)==102
for number,total,changed in [(31,994,54),(61,2159,130)]:
 target='constellation.test.TestConfig'+str(number);directory=base/('constellation-TestConfig'+str(number)+'-or-equivalence-20261122');f=directory/'verification.json';j=load(f);assert j['status']=='passed_original_TestConfig'+str(number)+'_OR_reassociation_equivalence';assert target not in seen and target in sources;seen.add(target);pins(j);assert j['input_sha256'][str(sources[target]/'FireSim.fir')]==D(sources[target]/'FireSim.fir') and j['input_sha256'][str(sources[target]/'FireSim.anno.json')]==D(sources[target]/'FireSim.anno.json');assert j['identical_reachable_instance_graph'] and j['exact_identical_reachable_definitions']+j['equivalent_OR_only_definitions']==total and j['equivalent_OR_only_definitions']==changed and all(r['missing_leaf_negative_rejected'] for r in j['proofs']);annotation=directory/'annotation-reference-closure.json';a=load(annotation);assert a['status']=='passed_all_nested_annotation_reference_closure' and a['proof_sha256']==D(f);rows.append({'target':target,'comparison':'pure_unobserved_internal_one_bit_OR_reassociation_only','exact_reachable_definitions':j['exact_identical_reachable_definitions'],'proved_OR_equivalent_definitions':changed,'proof':str(f),'proof_sha256':D(f),'nested_annotation_closure_sha256':D(annotation)});proofpaths.extend([f,annotation])
assert seen==set(sources) and len(rows)==104;fresh=base/'constellation-source-config-check-20261122/verification.json';j=load(fresh);assert j['returncode']==0 and j['inputs_unchanged'] and j['compiled_classes']==j['byte_identical_classes']==528;pins(j);proofpaths.append(fresh)
record={'status':'passed_all104_original_NoC_target_hardware_preservation_audit','verified_targets':104,'exact_source_body_targets':102,'separate_OR_reassociation_targets':2,'platform_baseline_cells_linked':1040,'input_sha256':{str(p):D(p) for p in proofpaths},'rows':rows,'distinct_artifacts_hashed':len(cache),'scope':'Every original standalone source-admitted NoC target is compared against its actual shared FireSim frontend input used by all ten platform baselines.102targets retain every reachable definition/instance byte-for-byte after source locations only.31and61 retain all other statements and use separate one-bit four-state OR reassociation proofs, with unobserved intermediate fanout and full nested annotation closure plus missing-leaf controls. Exact current source class freshness528reverified. No source exclusions counted as passes, no arithmetic/state/clock/reset/source traffic substitutions, no runtime/final-compiler/option-axis claim.','full_matrix_complete':False};(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],104,len(cache),'distinct artifacts',flush=True)

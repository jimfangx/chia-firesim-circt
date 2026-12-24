from pathlib import Path
import json,re,shutil,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
from hardware_fidelity import compare,collect
inventory=root/'.local/config-matrix/additional-unit-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text());verify_sources(manifest)
parent=root/'.local/config-matrix/additional-unit-fidelity-20261122/elaboration-results.json';record=json.loads(parent.read_text());entries={r['name']:r for r in record['elaborations']}
targets=[t for t in manifest['targets'] if t['name'].startswith('radiance.unittest.CoalescingSynthesisDummyLane')];assert len(targets)==4
selected=[];proofs=[];aliases=[]
reference=Path(entries['CoalescingSynthesisDummyLane4Config-original']['output'])/'FireSim.fir'
for t in targets:
 short=t['name'].rsplit('.',1)[-1];a,b=[entries[short+'-'+s] for s in ['original','firesim']]
 assert a['returncode']==b['returncode']==0
 for e in [a,b]:assert all(matrix.digest(Path(e['output'])/n)==h for n,h in e['products'].items())
 selected.extend([a,b]);proof=compare(Path(a['output'])/'FireSim.fir',Path(b['output'])/'FireSim.fir','TestHarness');assert proof['status']=='passed';dest=out/'fidelity'/(short+'.json');dest.parent.mkdir(exist_ok=True);matrix.write_json(dest,proof)
 alias=compare(reference,Path(a['output'])/'FireSim.fir','TestHarness');assert alias['status']=='passed';aliasfile=out/'fidelity'/(short+'-lane4-alias.json');matrix.write_json(aliasfile,alias)
 modules=collect(Path(a['output'])/'FireSim.fir');rams=[i for i in modules['DummyCoalescer']['instances'] if i['instance']=='rams' or i['instance'].startswith('rams_')];assert len(rams)==5
 active=False;driver_ports=None
 for line in (Path(a['output'])/'FireSim.fir').open():
  if line.startswith('  module '):active=line.split()[1]=='DummyDriver'
  if active and line.strip().startswith('output auto :'):driver_ports=set(map(int,re.findall(r'out_(\d+)\s*:',line)))
 assert driver_ports==set(range(4))
 destination=out/'inputs'/matrix.input_identity(manifest,t);destination.parent.mkdir(exist_ok=True);shutil.copytree(b['output'],destination)
 matrix.write_json(destination/'result.json',dict(b,status='elaborated',input_schema=matrix.INPUT_SCHEMA,frontend_sha256=manifest['frontend_sha256'],paired_source_receipt=str(dest),paired_source_receipt_sha256=matrix.digest(dest)))
 proofs.append({'target':t['name'],'proof':str(dest),'proof_sha256':matrix.digest(dest),'identical_original_harness_definitions':proof['identical_reachable_definitions']})
 aliases.append({'target':t['name'],'actual_original_driver_lanes':4,'actual_original_tlram_instances':5,'whole_source_hardware_identical_to_lane4':True,'proof':str(aliasfile),'proof_sha256':matrix.digest(aliasfile)})
 print(short,proof['identical_reachable_definitions'],'original definitions preserved; actual4lanes5RAMs',flush=True)
prefix=out/'selected-source-pair-prefix.json';matrix.write_json(prefix,{'elaborations':selected,'scope':'Closed completed8elaboration prefix copied from a still-running broader24elaboration source job; no claim the broader job is terminal.'})
result={'status':'passed','complete_original_compositions':[t['name'] for t in targets],'complete_original_harness_fidelity':proofs,'source_hardware_aliases':aliases,'input_sha256':{str(p):matrix.digest(p) for p in [Path(__file__),inventory,prefix,root/'automation/config_matrix/hardware_fidelity.py']},'scope':'Source-original four named coalescing synthesis-dummy UnitTest configurations. All retain original hardware/tests/durations/success. Actual emitted four-lane driver and fiveRAMs are identical across all four names because the original selector ignores its lane argument. Aliases are retained as distinct declarations, without claiming four distinct geometries. Full native/SDK/platform coverage separate.','full_matrix_complete':False}
matrix.write_json(out/'source-verification-dummy.json',result)

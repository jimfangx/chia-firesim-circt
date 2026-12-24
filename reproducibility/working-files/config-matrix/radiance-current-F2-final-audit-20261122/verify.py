from pathlib import Path
import json,hashlib
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;native=base/'radiance-firesim-ram-native-20261122';load=lambda p:json.loads(Path(p).read_text());hashes={};historical={};proofs={};archives=load(base/'radiance-canonical-source-repair-20261122/source-before/archive-map.json')
def D(p):
 p=str(Path(p).resolve())
 if p not in hashes:
  h=hashlib.sha256()
  with open(p,'rb') as stream:
   for block in iter(lambda:stream.read(4*1024*1024),b''):h.update(block)
  hashes[p]=h.hexdigest()
 return hashes[p]
def pin(path,sha):
 if D(path)==sha:return
 item=next((v for v in archives.values() if v['original_path']==str(Path(path).resolve()) and v['sha256']==sha),None);assert item and D(item['archive'])==sha,(path,sha);historical[str(Path(path).resolve())]={'expected_historical_sha256':sha,'resolved_original_archive':item['archive'],'canonical_current_sha256':D(path)}
def proof(relative,status):
 p=base/relative;d=load(p);assert d['status']==status,(relative,d['status']);D(p)
 for source,h in d.get('input_sha256',{}).items():pin(source,h)
 proofs[relative]={'sha256':D(p),'status':status};return d
hardware=proof('radiance-named-tensor-native-20261122/fidelity-verification-complete.json','passed_all_original_Radiance_hardware_checks_with_ABI_names_and_explicit_diagnostic_line_shift');assert hardware['identical_normalized_definitions']==5562 and hardware['original_bridge_constructors_unchanged']==12 and hardware['resource_changed_only_two_expected_private_module_call_identifiers']
lineage=proof('radiance-firesim-ram-native-20261122/input-lineage-verification.json','passed_resource_only_missing_FireSim_RAM_guard_input_lineage');assert lineage['exact_identical_full_module_definitions']==5562 and lineage['annotation_objects_compared']==12497 and lineage['expected_resource_annotation_copies']==4
ram=proof('radiance-firesim-ram-guard-20261122/RAM-verification-v3.json','passed_original_simulation_vs_fixed_FireSim_RAM_defined_behavior');assert ram['parameter_variants']==16 and ram['compared_words']==320000
frontend=proof('radiance-firesim-ram-frontend-20261122/frontend-build.json','built_isolated_missing_FireSim_RAM_guard_frontend');assert frontend['all_classes_and_other_resources_byte_identical'];assert D(frontend['frontend'])==frontend['frontend_sha256']
canonical=proof('radiance-canonical-source-repair-20261122/verification.json','canonical_three_file_repair_byte_identical_to_tested_sources')
for path,h in canonical['source_after'].items():assert D(path)==h
for item in archives.values():assert D(item['archive'])==item['sha256'];assert D(item['replacement'])==item['replacement_sha256']==D(item['original_path'])
rowfile=next(native.glob('rows/*/result.json'));row=load(rowfile);assert row['status']=='compiled' and row['returncode']==0 and row['target']=='chipyard.RadianceClusterConfig' and row['platform']=='f2';assert row['compiler_sha256']==D(row['command'][0])=='1cd6d69188e2ac98269f22c79cd0c29d27baa6c1c9326c1dbbb81a451f87653a';D(rowfile);candidate=rowfile.parent/'candidate';source=Path(row['input_dir'])
for p,h in row['inputs'].items():assert D(source/p)==h
for p,h in row['products'].items():assert D(candidate/p)==h
initial=proof('radiance-firesim-ram-native-20261122/product-verification.json','failed_actual_full_synthesis_RTL_consumer');resources=proof('radiance-firesim-ram-native-20261122/resource-verification.json','passed');assert D(native/'resource-verification.json')==initial['resource_audit_sha256'] and len(resources['required_files'])==167 and len(resources['header_only_resources'])==18
sdkfile=native/'SDK-verification.json';sdk=load(sdkfile);assert sdk['status']=='passed' and sdk['verified_rows']==1 and D(sdkfile)==initial['SDK_verification_sha256'];sdkr=native/'sdk'/row['row_id']/'result.json';sdkrow=load(sdkr);assert sdkrow['returncode']==0 and sdkrow['compiler_receipt_sha256']==D(rowfile)
for path,h in sdkrow['input_sha256'].items():pin(path,h)
D(sdkr)
profile=proof('radiance-source-verilator-profile-v2-20261122/verification.json','passed_same_full_Radiance_RTL_consumer_with_source_FPnew_diagnostic_profile');assert profile['returncode']==0 and profile['error_lines']==[];lint=base/'radiance-source-verilator-profile-v2-20261122/full-synthesis-lint.log';assert D(lint)==profile['log_sha256'];assert profile['command'].index(str(base/'radiance-source-verilator-profile-v2-20261122/original-fpnew-rules.vlt'))<profile['command'].index(str(native/'published-resource-payload/FireSim-generated.sv'))
controls=proof('radiance-source-verilator-profile-20261122/controls/verification.json','passed_source_profile_region_boundary_and_structural_negative_controls');assert [c['returncode']==0 for c in controls['cases']]==[False,True,False,False]
payloadfile=native/'published-resource-payload/FireSim-generated.resource-payload.json';payload=load(payloadfile);assert D(payloadfile)==initial['resource_payload_sha256'] and payload['resource_preprocessor_defines']==['FIRESIM']
for n,h in payload['outputs'].items():assert D(payloadfile.parent/n)==h
for helper in ['publication_resources.py','verify_resource_headers.py','verify_blackboxes.py']:
 assert D(root/'sims/firesim/sim/goldengate-circt/tools'/helper)==D(base/'resource-publisher-integration-firesim-define-20261122/tools'/helper)
D(Path(__file__));record=dict(status='passed_independent_current1cd6_Radiance_F2_original_hardware_RAM_native_SDK_resources_full_RTL_consumer_audit',target=row['target'],platform=row['platform'],compiler_sha256=row['compiler_sha256'],frontend_sha256=frontend['frontend_sha256'],proofs=proofs,input_sha256=hashes,historical_source_resolution=historical,original_module_definitions_preserved=5562,source_annotation_objects_compared=12497,original_required_resources=167,header_only_resources=18,RAM_defined_behavior_comparisons=320000,full_RTL_consumer_returncode=0,source_FPnew_diagnostic_regions=profile['original_FPnew_diagnostic_regions'],scope='Original RadianceClusterConfig F2 hardware; explicit private tensor precision/dimension naming, corresponding four source-line diagnostics and exactly missing two-directive FireSim RAM guard repair. Canonical sources match tested frontend snapshots. Native1cd6 compiled, original hardware/source lineage,16variant RAM behavioral reference, real SDK header compilation,167resources18headers and entire FPGATop synthesis RTL consumer passed. Consumer uses unchanged RTL, original FPnew BLKANDNBLK rule restricted to exact source regions, and raised RAM loop expansion limits. Historical canonical source pins resolve only to byte-verified pre-repair archives. Initial failed generic-profile and incorrectly ordered profile receipts remain failures. No full SDK metasim link/runtime, other platform/options, bitstream/FPGA, whole compiler equivalence or full matrix claim.',full_matrix_complete=False);(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(hashes),'artifacts',flush=True)
